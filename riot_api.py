"""
Riot Games Developer API Client for League 5-Stack Coordinator.
Interacts with:
- Account-v1 (Riot ID to PUUID resolution)
- Match-v5 (Match lists and Match detail parsing)
"""

import aiohttp
import asyncio
from typing import Dict, List, Optional, Tuple
import urllib.parse
from datetime import datetime
from rating_engine import evaluate_match_lineup_and_mvp

QUEUE_NAMES = {
    400: "Normal Draft",
    420: "Ranked Solo/Duo",
    430: "Blind Pick",
    440: "Ranked Flex",
    490: "Quickplay",
    700: "Clash",
    720: "ARAM Clash",
    830: "Co-op vs AI",
    840: "Co-op vs AI",
    850: "Co-op vs AI",
    900: "ARAM",
    1700: "Arena",
    1900: "Pick URF",
}

SUMMONERS_RIFT_QUEUES = frozenset({400, 420, 430, 440, 490, 700})

POSITION_MAP = {
    "TOP": "Top",
    "JUNGLE": "Jungle",
    "MIDDLE": "Mid",
    "BOTTOM": "Bot",
    "UTILITY": "Support"
}

DEFAULT_HTTP_TIMEOUT_SEC = 15
MAX_RATE_LIMIT_RETRIES = 3


def is_summoners_rift_queue(queue_id: Optional[int]) -> bool:
    """Returns True for standard 5v5 Summoner's Rift queues (or unknown/manual queue_id 0)."""
    if queue_id is None or queue_id == 0:
        return True
    return int(queue_id) in SUMMONERS_RIFT_QUEUES

def _is_position_in_lane(pos_role: str, x: Optional[int], y: Optional[int]) -> bool:
    """
    Approximate Summoner's Rift lane corridor check (map coordinates ~0..14800)
    used to detect early cross-map roam takedowns (< 14m).
    """
    if x is None or y is None:
        return True
    if pos_role == "TOP":
        return x < 4800 and y > 10000
    if pos_role == "BOTTOM" or pos_role == "UTILITY":
        return y < 4800 and x > 10000
    if pos_role == "MIDDLE":
        return abs(x - y) <= 2800 and 3000 <= x <= 12000 and 3000 <= y <= 12000
    return False


def _is_any_lane_position(x: Optional[int], y: Optional[int]) -> bool:
    """Returns True if (x, y) falls inside Top, Mid, or Bot lane corridors (used for jungle ganks)."""
    if x is None or y is None:
        return False
    return (
        _is_position_in_lane("TOP", x, y)
        or _is_position_in_lane("MIDDLE", x, y)
        or _is_position_in_lane("BOTTOM", x, y)
    )


REMAKE_MAX_DURATION_SEC = 300  # 5 minutes


def is_remake_match(match_data: dict) -> bool:
    """
    Detects whether a Riot Match-v5 payload represents a remake:
    - Any participant has `gameEndedInEarlySurrender == True`, OR
    - `gameDuration` is positive and strictly under 5 minutes (300 seconds).
    """
    if not match_data or "info" not in match_data:
        return False
    info = match_data["info"]
    participants = info.get("participants", [])
    if any(bool(p.get("gameEndedInEarlySurrender")) for p in participants):
        return True
    game_duration_sec = info.get("gameDuration")
    if isinstance(game_duration_sec, (int, float)) and 0 < game_duration_sec < REMAKE_MAX_DURATION_SEC:
        return True
    return False


class RiotAPIClient:
    def __init__(self, api_key: str, region: str = "americas"):
        self.api_key = api_key.strip() if api_key else ""
        self.region = region.lower().strip() or "americas"
        self.base_url = f"https://{self.region}.api.riotgames.com"
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={"X-Riot-Token": self.api_key},
                timeout=aiohttp.ClientTimeout(total=DEFAULT_HTTP_TIMEOUT_SEC),
            )
        return self._session

    async def _request_json(
        self,
        url: str,
        context: str,
        max_retries: int = MAX_RATE_LIMIT_RETRIES,
        retry_on_429: bool = True,
    ):
        """Executes a Riot API GET request with bounded HTTP 429 backoff and timeouts."""
        session = await self._get_session()
        attempts = max(1, max_retries + 1) if retry_on_429 else 1

        for attempt in range(attempts):
            try:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        return await resp.json()
                    if resp.status == 404:
                        return None
                    if resp.status in (401, 403):
                        print(f"[RiotAPI] Error {resp.status} in {context}: Riot API Key is invalid or expired.")
                        return None
                    if resp.status == 429:
                        raw_retry = resp.headers.get("Retry-After", "5")
                        try:
                            retry_after = max(1.0, min(30.0, float(raw_retry)))
                        except (TypeError, ValueError):
                            retry_after = 5.0
                        if not retry_on_429:
                            print(f"[RiotAPI] Rate limit hit in {context}. Retry after: {retry_after}s (retries disabled)")
                            return None
                        if attempt >= attempts - 1:
                            print(f"[RiotAPI] Rate limit hit in {context}. Retry after: {retry_after}s (exhausted retries)")
                            return None
                        print(f"[RiotAPI] Rate limit hit in {context}. Retrying after {retry_after}s ({attempt + 1}/{attempts - 1})...")
                        await asyncio.sleep(retry_after)
                        continue
                    text = await resp.text()
                    print(f"[RiotAPI] {context} error {resp.status}: {text[:200]}")
                    return None
            except Exception as e:
                print(f"[RiotAPI] Exception in {context}: {e}")
                return None
        return None

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    def is_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("RGAPI-your-riot"))

    async def get_account_by_riot_id(self, game_name: str, tag_line: str) -> Optional[dict]:
        """
        Fetches Riot account details (puuid, gameName, tagLine).
        Endpoint: GET /riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}
        """
        if not self.is_configured():
            return None

        clean_game_name = urllib.parse.quote(game_name.strip())
        clean_tag_line = urllib.parse.quote(tag_line.strip().lstrip("#"))
        url = f"{self.base_url}/riot/account/v1/accounts/by-riot-id/{clean_game_name}/{clean_tag_line}"
        res = await self._request_json(url, "get_account_by_riot_id", retry_on_429=False)
        return res if isinstance(res, dict) else None

    async def get_recent_match_ids(self, puuid: str, count: int = 5, start_time: Optional[int] = None) -> List[str]:
        """
        Fetches list of recent match IDs for a player's PUUID.
        Endpoint: GET /lol/match/v5/matches/by-puuid/{puuid}/ids
        """
        if not self.is_configured() or not puuid:
            return []

        url = f"{self.base_url}/lol/match/v5/matches/by-puuid/{puuid}/ids?count={count}"
        if start_time:
            url += f"&startTime={start_time}"

        res = await self._request_json(url, "get_recent_match_ids")
        return res if isinstance(res, list) else []

    async def get_match_details(self, match_id: str) -> Optional[dict]:
        """
        Fetches detailed match JSON payload for a specific matchId.
        Endpoint: GET /lol/match/v5/matches/{matchId}
        """
        if not self.is_configured() or not match_id:
            return None

        url = f"{self.base_url}/lol/match/v5/matches/{match_id}"
        res = await self._request_json(url, f"get_match_details ({match_id})")
        return res if isinstance(res, dict) else None

    async def get_match_timeline(self, match_id: str) -> Optional[dict]:
        """
        Fetches Match-v5 timeline JSON payload for a specific matchId.
        Endpoint: GET /lol/match/v5/matches/{matchId}/timeline
        """
        if not self.is_configured() or not match_id:
            return None

        url = f"{self.base_url}/lol/match/v5/matches/{match_id}/timeline"
        res = await self._request_json(url, f"get_match_timeline ({match_id})")
        return res if isinstance(res, dict) else None

    @staticmethod
    def extract_timeline_player_metrics(timeline_data: Optional[dict], match_data: dict) -> Dict[str, dict]:
        """
        Extracts per-PUUID laning differentials (10m & 15m gold/CS vs lane opponent)
        and death timing distribution (early <14m, mid 14-25m, late >=25m, pre-objective deaths)
        from a Riot Match-v5 timeline payload.
        """
        if not timeline_data or not match_data:
            return {}
        frames = (timeline_data.get("info") or {}).get("frames") or []
        participants = (match_data.get("info") or {}).get("participants") or []
        if not frames or not participants:
            return {}

        # Map participantId (1-10) -> participant metadata
        pid_to_puuid: Dict[int, str] = {}
        pid_to_team_pos: Dict[int, Tuple[int, str]] = {}
        pos_by_team: Dict[Tuple[int, str], int] = {}

        for idx, p in enumerate(participants, start=1):
            pid = int(p.get("participantId") or idx)
            puuid = p.get("puuid")
            if not puuid:
                continue
            team_id = int(p.get("teamId") or (100 if pid <= 5 else 200))
            pos = (p.get("teamPosition") or "").upper()
            pid_to_puuid[pid] = puuid
            pid_to_team_pos[pid] = (team_id, pos)
            if pos:
                pos_by_team[(team_id, pos)] = pid

        def _get_frame_at_minute(minute: int) -> Optional[dict]:
            target_ms = minute * 60_000
            best_frame = None
            best_diff = None
            for fr in frames:
                ts = fr.get("timestamp", 0)
                diff = abs(ts - target_ms)
                if best_diff is None or diff < best_diff:
                    best_diff = diff
                    best_frame = fr
            # Only accept frame if match actually reached close to that minute (within 45s)
            if best_frame is not None and best_diff is not None and best_diff <= 45_000:
                return best_frame
            return None

        frame_10 = _get_frame_at_minute(10)
        frame_15 = _get_frame_at_minute(15)

        def _extract_frame_stats(frame: Optional[dict], pid: Optional[int]) -> Tuple[Optional[int], Optional[int], Optional[int], Optional[int]]:
            if not frame or pid is None:
                return None, None, None, None
            pf = (frame.get("participantFrames") or {}).get(str(pid))
            if not isinstance(pf, dict):
                return None, None, None, None
            gold = pf.get("totalGold")
            xp = pf.get("xp")
            level = pf.get("level")
            cs = int(pf.get("minionsKilled", 0)) + int(pf.get("jungleMinionsKilled", 0))
            return (
                int(gold) if gold is not None else None,
                cs,
                int(xp) if xp is not None else None,
                int(level) if level is not None else None,
            )

        # Precompute team gold differential per frame timestamp for comeback/deficit detection
        frame_team_gold_diff: List[Tuple[int, int]] = []
        for fr in frames:
            pframes = fr.get("participantFrames") or {}
            t100_g = 0
            t200_g = 0
            has_t100 = False
            has_t200 = False
            for pid_k, (tid, _pos) in pid_to_team_pos.items():
                pf = pframes.get(str(pid_k))
                if isinstance(pf, dict) and pf.get("totalGold") is not None:
                    if tid == 100:
                        t100_g += int(pf["totalGold"])
                        has_t100 = True
                    elif tid == 200:
                        t200_g += int(pf["totalGold"])
                        has_t200 = True
            if has_t100 and has_t200:
                frame_team_gold_diff.append((int(fr.get("timestamp") or 0), t100_g - t200_g))

        def _team_gold_diff_at(ts: int, team_id: int) -> Optional[int]:
            if not frame_team_gold_diff:
                return None
            best_ts, best_diff = min(frame_team_gold_diff, key=lambda x: abs(x[0] - ts))
            if abs(best_ts - ts) > 90_000:
                return None
            return best_diff if team_id == 100 else -best_diff

        # Collect death, takedown, elite monster, and building events with team ownership
        death_events: Dict[int, List[dict]] = {pid: [] for pid in pid_to_puuid}
        takedown_events: Dict[int, List[dict]] = {pid: [] for pid in pid_to_puuid}
        team_kills_ts: Dict[int, List[int]] = {100: [], 200: []}
        elite_monster_events: List[Tuple[int, Optional[int]]] = []
        building_events: List[Tuple[int, Optional[int]]] = []

        for fr in frames:
            for ev in fr.get("events") or []:
                ev_type = ev.get("type")
                ts = int(ev.get("timestamp") or 0)
                if ev_type == "CHAMPION_KILL":
                    victim_id = ev.get("victimId")
                    killer_id = ev.get("killerId")
                    assists_ids = ev.get("assistingParticipantIds") or []
                    shutdown = int(ev.get("shutdownBounty") or 0)
                    pos_xy = ev.get("position") or {}
                    ev_x = pos_xy.get("x")
                    ev_y = pos_xy.get("y")

                    if victim_id in death_events:
                        death_events[victim_id].append({"ts": ts, "shutdown": shutdown})
                    if killer_id in pid_to_team_pos:
                        ktid = pid_to_team_pos[killer_id][0]
                        team_kills_ts[ktid].append(ts)
                        takedown_events[killer_id].append({
                            "ts": ts,
                            "is_kill": True,
                            "shutdown": shutdown,
                            "x": ev_x,
                            "y": ev_y,
                        })
                    for aid in assists_ids:
                        if aid in takedown_events:
                            takedown_events[aid].append({
                                "ts": ts,
                                "is_kill": False,
                                "shutdown": 0,
                                "x": ev_x,
                                "y": ev_y,
                            })
                elif ev_type == "ELITE_MONSTER_KILL":
                    ktid = ev.get("killerTeamId")
                    if ktid is None and ev.get("killerId") in pid_to_team_pos:
                        ktid = pid_to_team_pos[ev["killerId"]][0]
                    elite_monster_events.append((ts, int(ktid) if ktid in (100, 200) else None))
                elif ev_type == "BUILDING_KILL":
                    lost_tid = ev.get("teamId")
                    destroyer_tid = None
                    if lost_tid == 100:
                        destroyer_tid = 200
                    elif lost_tid == 200:
                        destroyer_tid = 100
                    elif ev.get("killerId") in pid_to_team_pos:
                        destroyer_tid = pid_to_team_pos[ev["killerId"]][0]
                    building_events.append((ts, destroyer_tid))

        metrics_by_puuid: Dict[str, dict] = {}
        for pid, puuid in pid_to_puuid.items():
            team_id, pos = pid_to_team_pos[pid]
            opp_team = 200 if team_id == 100 else 100
            opp_pid = pos_by_team.get((opp_team, pos)) if pos else None

            g10, cs10, xp10, _lvl10 = _extract_frame_stats(frame_10, pid)
            og10, ocs10, oxp10, _olvl10 = _extract_frame_stats(frame_10, opp_pid)
            g15, cs15, xp15, lvl15 = _extract_frame_stats(frame_15, pid)
            og15, ocs15, oxp15, olvl15 = _extract_frame_stats(frame_15, opp_pid)

            p_deaths = death_events.get(pid, [])
            p_takedowns = takedown_events.get(pid, [])
            deaths_ts = [d["ts"] for d in p_deaths]

            early_deaths = sum(1 for ts in deaths_ts if ts < 14 * 60_000)
            mid_deaths = sum(1 for ts in deaths_ts if 14 * 60_000 <= ts < 25 * 60_000)
            late_deaths = sum(1 for ts in deaths_ts if ts >= 25 * 60_000)

            pre_obj_deaths = sum(
                1
                for d_ts in deaths_ts
                if any(
                    0 <= (m_ts - d_ts) <= 60_000 and (m_tid is None or m_tid != team_id)
                    for m_ts, m_tid in elite_monster_events
                )
            )
            pre_building_deaths = sum(
                1
                for d_ts in deaths_ts
                if any(
                    0 <= (b_ts - d_ts) <= 45_000 and b_tid == opp_team
                    for b_ts, b_tid in building_events
                )
            )

            ally_kill_times = team_kills_ts.get(team_id, [])
            trade_deaths = sum(
                1
                for d_ts in deaths_ts
                if (
                    sum(1 for k_ts in ally_kill_times if abs(k_ts - d_ts) <= 20_000) >= 2
                    or any(0 <= (m_ts - d_ts) <= 45_000 and m_tid == team_id for m_ts, m_tid in elite_monster_events)
                )
            )

            obj_converting_takedowns = sum(
                1
                for td in p_takedowns
                if (
                    any(0 <= (m_ts - td["ts"]) <= 60_000 and m_tid == team_id for m_ts, m_tid in elite_monster_events)
                    or any(0 <= (b_ts - td["ts"]) <= 60_000 and b_tid == team_id for b_ts, b_tid in building_events)
                )
            )

            early_roam_takedowns = sum(
                1
                for td in p_takedowns
                if td["ts"] < 14 * 60_000
                and (
                    (pos == "JUNGLE" and _is_any_lane_position(td["x"], td["y"]))
                    or (pos in ("TOP", "MIDDLE", "BOTTOM", "UTILITY") and not _is_position_in_lane(pos, td["x"], td["y"]))
                )
            )

            deficit_takedowns = sum(
                1
                for td in p_takedowns
                if (_team_gold_diff_at(td["ts"], team_id) or 0) <= -2000
            )

            shutdown_gold_earned = sum(int(td["shutdown"]) for td in p_takedowns if td["is_kill"])
            shutdown_gold_given = sum(int(d["shutdown"]) for d in p_deaths)

            entry: Dict[str, object] = {
                "early_deaths": early_deaths,
                "mid_deaths": mid_deaths,
                "late_deaths": late_deaths,
                "pre_objective_deaths": pre_obj_deaths,
                "pre_building_deaths": pre_building_deaths,
                "trade_deaths": trade_deaths,
                "objective_converting_takedowns": obj_converting_takedowns,
                "early_roam_takedowns": early_roam_takedowns,
                "deficit_takedowns": deficit_takedowns,
                "shutdown_gold_earned": shutdown_gold_earned,
                "shutdown_gold_given": shutdown_gold_given,
            }
            if g10 is not None and og10 is not None:
                entry["gold_diff_10"] = g10 - og10
            if cs10 is not None and ocs10 is not None:
                entry["cs_diff_10"] = cs10 - ocs10
            if xp10 is not None and oxp10 is not None:
                entry["xp_diff_10"] = xp10 - oxp10
            if g15 is not None and og15 is not None:
                entry["gold_diff_15"] = g15 - og15
            if cs15 is not None and ocs15 is not None:
                entry["cs_diff_15"] = cs15 - ocs15
            if xp15 is not None and oxp15 is not None:
                entry["xp_diff_15"] = xp15 - oxp15
            if lvl15 is not None and olvl15 is not None:
                entry["level_diff_15"] = lvl15 - olvl15

            metrics_by_puuid[puuid] = entry

        return metrics_by_puuid

    def parse_squad_match(
        self,
        match_data: dict,
        linked_puuids: Dict[str, dict],
        min_squad_size: int = 2,
        timeline_data: Optional[dict] = None,
    ) -> Optional[dict]:
        """
        Analyzes a match payload to check if members of the squad played together on the same team.
        Returns formatted match record for StatsManager.log_match, or None if not a squad match.

        Parameters:
        - match_data: Complete Match-v5 API payload.
        - linked_puuids: Map of PUUID -> {"name": discord/group_name, ...}
        - min_squad_size: Minimum number of linked players required on the same team (default: 2)
        """
        if not match_data or "info" not in match_data:
            return None

        info = match_data["info"]
        participants = info.get("participants", [])
        if not participants:
            return None

        match_id = match_data.get("metadata", {}).get("matchId", "")
        queue_id = info.get("queueId", 0)
        mode_name = QUEUE_NAMES.get(queue_id, info.get("gameMode", "Custom/Normal"))
        game_duration_sec = info.get("gameDuration", 0)
        duration_min = round(game_duration_sec / 60, 1)

        # Separate participants into Team 100 (Blue) and Team 200 (Red)
        team_100 = [p for p in participants if p.get("teamId") == 100]
        team_200 = [p for p in participants if p.get("teamId") == 200]

        # Find squad members on each team
        squad_team_100 = [p for p in team_100 if p.get("puuid") in linked_puuids]
        squad_team_200 = [p for p in team_200 if p.get("puuid") in linked_puuids]

        # Choose the team that contains the squad
        target_squad = squad_team_100 if len(squad_team_100) >= len(squad_team_200) else squad_team_200
        squad_team_id = 100 if target_squad is squad_team_100 else 200
        full_team = team_100 if squad_team_id == 100 else team_200
        enemy_team = team_200 if squad_team_id == 100 else team_100

        if len(target_squad) < min_squad_size:
            return None

        # Index direct lane opponents by normalized Riot teamPosition
        enemy_by_pos: Dict[str, dict] = {}
        for ep in enemy_team:
            epos = (ep.get("teamPosition") or "").upper()
            if epos and epos not in enemy_by_pos:
                enemy_by_pos[epos] = ep

        # Extract team-wide objective totals from Match-v5 info.teams for relative objective share
        team_objectives: Dict[str, int] = {}
        for team_obj in info.get("teams") or []:
            if int(team_obj.get("teamId") or 0) == squad_team_id:
                objs = team_obj.get("objectives") or {}
                team_objectives = {
                    "dragons": int((objs.get("dragon") or {}).get("kills", 0)),
                    "barons": int((objs.get("baron") or {}).get("kills", 0)),
                    "heralds": int((objs.get("riftHerald") or {}).get("kills", 0)),
                    "horde": int((objs.get("horde") or {}).get("kills", 0)),
                    "towers": int((objs.get("tower") or {}).get("kills", 0)),
                }
                break

        total_match_kills = sum(int(p.get("kills", 0)) for p in participants)
        enemy_kills = sum(int(p.get("kills", 0)) for p in enemy_team)

        # Determine outcome (remakes are tracked separately from proper wins/losses)
        is_remake = is_remake_match(match_data)
        win = target_squad[0].get("win", False)
        result_str = "REMAKE" if is_remake else ("WIN" if win else "LOSS")

        # Map players and determine roles (avoid silent overwrite in ARAM / non-role queues)
        lineup = {}
        team_kills = sum(p.get("kills", 0) for p in full_team)
        timeline_metrics = (
            self.extract_timeline_player_metrics(timeline_data, match_data)
            if timeline_data and not is_remake
            else {}
        )

        for p in full_team:
            puuid = p.get("puuid")
            is_squad_member = puuid in linked_puuids
            player_display_name = (
                linked_puuids[puuid]["name"]
                if is_squad_member
                else f"{p.get('riotIdGameName', 'Player')}#{p.get('riotIdTagline', '')}"
            )

            raw_pos = (p.get("teamPosition") or "").upper()
            base_role = POSITION_MAP.get(raw_pos, raw_pos or "Flex")
            role = base_role
            if role in lineup:
                suffix = 2
                while f"{base_role}_{suffix}" in lineup:
                    suffix += 1
                role = f"{base_role}_{suffix}"

            kills = p.get("kills", 0)
            deaths = p.get("deaths", 0)
            assists = p.get("assists", 0)
            champ = p.get("championName", "Unknown")
            damage = p.get("totalDamageDealtToChampions", 0)
            gold_earned = p.get("goldEarned", 0)
            vision = p.get("visionScore", 0)
            challenges = p.get("challenges") or {}

            heal_shield = (
                challenges.get("effectiveHealAndShielding")
                or (p.get("totalHealsOnTeammates", 0) + p.get("totalDamageShieldedOnTeammates", 0))
            )

            entry = {
                "player": player_display_name,
                "puuid": puuid,
                "is_squad": is_squad_member,
                "has_riot_objective_fields": any(
                    k in p for k in ("damageDealtToTurrets", "damageDealtToObjectives", "turretTakedowns")
                ),
                "has_riot_frontline_fields": any(
                    k in p for k in ("totalDamageTaken", "damageSelfMitigated")
                ),
                "champion": champ,
                "kills": kills,
                "deaths": deaths,
                "assists": assists,
                "damage": damage,
                "cs": p.get("totalMinionsKilled", 0) + p.get("neutralMinionsKilled", 0),
                "vision": vision,
                "gold_earned": gold_earned,
                "time_spent_dead": int(p.get("totalTimeSpentDead", 0)),
                "damage_taken": p.get("totalDamageTaken", 0),
                "damage_mitigated": p.get("damageSelfMitigated", 0),
                "objective_damage": p.get("damageDealtToObjectives", 0),
                "turret_damage": p.get("damageDealtToTurrets", 0),
                "turret_takedowns": p.get("turretTakedowns", 0),
                "turret_plates": challenges.get("turretPlatesTaken", 0),
                "cc_score": p.get("timeCCingOthers", 0),
                "effective_heal_shield": round(float(heal_shield or 0), 1),
                "wards_placed": p.get("wardsPlaced", 0),
                "wards_killed": p.get("wardsKilled", challenges.get("wardTakedowns", 0)),
                "control_wards_placed": challenges.get("controlWardsPlaced", p.get("detectorWardsPlaced", 0)),
                "kill_participation": round(float(challenges.get("killParticipation", (kills + assists) / max(1, team_kills))), 3),
                "team_damage_pct": round(float(challenges.get("teamDamagePercentage", 0.0)), 3),
                "damage_taken_pct": round(float(challenges.get("damageTakenOnTeamPercentage", 0.0)), 3),
                "solo_kills": challenges.get("soloKills", 0),
                "outnumbered_kills": challenges.get("outnumberedKills", 0),
                "dragon_takedowns": challenges.get("dragonTakedowns", 0),
                "baron_takedowns": challenges.get("baronTakedowns", 0),
                "rift_herald_takedowns": challenges.get("riftHeraldTakedowns", 0),
                "void_monster_kills": challenges.get("voidMonsterKill", 0),
                "objectives_stolen": p.get("objectivesStolen", challenges.get("epicMonsterSteals", 0)),
                "save_ally_from_death": challenges.get("saveAllyFromDeath", 0),
                "immobilize_and_kill_with_ally": challenges.get("immobilizeAndKillWithAlly", 0),
                "pick_kill_with_ally": challenges.get("pickKillWithAlly", 0),
                "knock_into_team_kills": challenges.get("knockEnemyIntoTeamAndKill", 0),
                "laning_gold_xp_advantage": challenges.get("laningPhaseGoldExpAdvantage", 0),
                "max_cs_advantage": round(float(challenges.get("maxCsAdvantageOnLaneOpponent", 0.0)), 1),
                "max_level_lead": challenges.get("maxLevelLeadLaneOpponent", 0),
                "first_blood_contrib": bool(p.get("firstBloodKill") or p.get("firstBloodAssist")),
                "first_tower_contrib": bool(p.get("firstTowerKill") or p.get("firstTowerAssist")),
                "roam_kills_early": int(challenges.get("killsOnOtherLanesEarlyJungleAsLaner", 0)),
                "takedowns_early": int(challenges.get("takedownsFirstXMinutes", 0)),
                "enemy_jungle_cs": int(challenges.get("enemyJungleMonsterKills", 0)),
                "vision_adv_lane_opp": round(float(challenges.get("visionScoreAdvantageLaneOpponent", 0.0)), 3),
                "river_pink_coverage": round(float(challenges.get("controlWardTimeCoverageInRiverOrEnemyHalf", 0.0)), 3),
                "ward_takedowns_early": int(challenges.get("wardTakedownsBefore20M", 0)),
                "bounty_gold": round(float(challenges.get("bountyGold", 0.0)), 1),
            }

            opp = enemy_by_pos.get(raw_pos) if raw_pos else None
            if opp:
                opp_gold = int(opp.get("goldEarned", 0))
                opp_dmg = int(opp.get("totalDamageDealtToChampions", 0))
                opp_vis = int(opp.get("visionScore", 0))
                if gold_earned > 0 or opp_gold > 0:
                    entry["opp_gold_diff"] = gold_earned - opp_gold
                if damage > 0 or opp_dmg > 0:
                    entry["opp_damage_diff"] = damage - opp_dmg
                if vision > 0 or opp_vis > 0:
                    entry["opp_vision_diff"] = vision - opp_vis

            if puuid and puuid in timeline_metrics:
                entry["timeline"] = timeline_metrics[puuid]
            lineup[role] = entry

        # Timestamp formatting
        game_end_ts = info.get("gameEndTimestamp") or info.get("gameStartTimestamp") or 0
        if game_end_ts:
            match_date = datetime.fromtimestamp(game_end_ts / 1000).strftime("%Y-%m-%d %H:%M")
        else:
            match_date = datetime.now().strftime("%Y-%m-%d %H:%M")

        # Assemble normalized match record
        record = {
            "match_id": match_id,
            "date": match_date,
            "mode": mode_name,
            "queue_id": queue_id,
            "is_summoners_rift": is_summoners_rift_queue(queue_id),
            "result": result_str,
            "is_remake": is_remake,
            "duration_min": duration_min,
            "total_match_kills": total_match_kills,
            "enemy_kills": enemy_kills,
            "mvp": "N/A" if is_remake else target_squad[0].get("riotIdGameName", "Squad"),
            "squad_players": list(dict.fromkeys(linked_puuids[p["puuid"]]["name"] for p in target_squad)),
            "lineup": lineup,
        }
        if team_objectives:
            record["team_objectives"] = team_objectives

        if not is_remake:
            evaluate_match_lineup_and_mvp(record)
        return record
