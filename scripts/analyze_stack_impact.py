"""Analyze 3-, 4-, and 5-stack match frequency before and after bot launch.

Reads linked squad PUUIDs from ``data/league_stats.json``, queries Riot's
Match-v5 API across a configurable lookback window (default: 365 days), and
prints a before-vs-after comparison normalized to matches per week.

Usage:
    python scripts/analyze_stack_impact.py --launch-date 2026-11-05
    python scripts/analyze_stack_impact.py --launch-date 2026-11-05 --days 365 --data data/league_stats.json
"""

import argparse
import asyncio
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# Ensure repository root is importable when executed as `python scripts/...`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from riot_api import RiotAPIClient, is_remake_match, is_summoners_rift_queue

DEFAULT_CACHE_PATH = REPO_ROOT / "data" / "impact_match_cache.json"
DEFAULT_STATS_PATH = REPO_ROOT / "data" / "league_stats.json"


def _load_env_fallback(env_path: Path) -> None:
    """Populate missing env vars from a .env file without extra dependencies."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_puuid_to_member(stats_path: Path) -> Dict[str, str]:
    """Map every linked Riot PUUID to its owning Discord member ID.

    Mapping back to member ID prevents a single player's alt accounts from
    being double-counted if they ever appeared in the same match.
    """
    if not stats_path.is_file():
        raise FileNotFoundError(
            f"Stats file not found at {stats_path}. Copy your league_stats.json "
            "here or pass --data <path>."
        )

    data = json.loads(stats_path.read_text(encoding="utf-8"))
    users = data.get("users", {})
    puuid_map: Dict[str, str] = {}

    for user_id, profile in users.items():
        if not isinstance(profile, dict):
            continue
        puuids = profile.get("puuids")
        if isinstance(puuids, list):
            for puuid in puuids:
                if puuid:
                    puuid_map[str(puuid)] = str(user_id)
        legacy_puuid = profile.get("puuid")
        if legacy_puuid:
            puuid_map[str(legacy_puuid)] = str(user_id)

    return puuid_map


def parse_launch_date(value: str) -> datetime:
    """Parse YYYY-MM-DD as midnight UTC."""
    try:
        dt = datetime.strptime(value, "%Y-%m-%d")
        return dt.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid --launch-date '{value}'. Expected YYYY-MM-DD."
        ) from exc


async def fetch_all_match_ids(
    client: RiotAPIClient,
    puuids: List[str],
    start_ts: int,
    end_ts: int,
    queue_filter: Optional[int] = None,
) -> Set[str]:
    """Paginate Match-v5 match IDs for all linked PUUIDs in [start_ts, end_ts]."""
    all_ids: Set[str] = set()
    page_size = 100

    for idx, puuid in enumerate(puuids, start=1):
        start = 0
        player_count = 0
        while True:
            params = [
                f"startTime={start_ts}",
                f"endTime={end_ts}",
                f"start={start}",
                f"count={page_size}",
            ]
            if queue_filter is not None:
                params.append(f"queue={queue_filter}")
            url = f"{client.base_url}/lol/match/v5/matches/by-puuid/{puuid}/ids?{'&'.join(params)}"
            batch = await client._request_json(url, context=f"impact_ids({puuid[:8]})")
            if not batch or not isinstance(batch, list):
                break
            all_ids.update(batch)
            player_count += len(batch)
            if len(batch) < page_size:
                break
            start += page_size
            # Gentle pacing for Riot personal API keys (20 req/s, 100 req/2m).
            await asyncio.sleep(1.25)

        print(f"  [{idx}/{len(puuids)}] PUUID {puuid[:8]}... -> {player_count} matches")
        await asyncio.sleep(1.25)

    return all_ids


def load_cache(cache_path: Path) -> Dict[str, dict]:
    """Load cached match summaries keyed by match ID."""
    if not cache_path.is_file():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def save_cache(cache_path: Path, cache: Dict[str, dict]) -> None:
    """Persist match summaries to disk so re-runs skip already-fetched matches."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")


async def fetch_match_summaries(
    client: RiotAPIClient,
    match_ids: List[str],
    puuid_map: Dict[str, str],
    cache_path: Path,
    summoners_rift_only: bool = True,
) -> Dict[str, dict]:
    """Fetch and cache lightweight stack-size summaries for each match ID."""
    cache = load_cache(cache_path)
    missing = [mid for mid in match_ids if mid not in cache]
    if missing:
        print(f"Fetching {len(missing)} uncached matches ({len(cache)} cached)...")
    else:
        print(f"All {len(match_ids)} matches loaded from cache.")

    for idx, match_id in enumerate(missing, start=1):
        match_data = await client.get_match_details(match_id)
        if not match_data or "info" not in match_data:
            continue

        info = match_data["info"]
        queue_id = info.get("queueId")
        if is_remake_match(match_data):
            cache[match_id] = {"skip": True, "reason": "remake"}
        elif summoners_rift_only and not is_summoners_rift_queue(queue_id):
            cache[match_id] = {"skip": True, "reason": f"queue_{queue_id}"}
        else:
            team_members: Dict[int, Set[str]] = defaultdict(set)
            for p in info.get("participants", []):
                puuid = str(p.get("puuid", ""))
                member_id = puuid_map.get(puuid)
                team_id = p.get("teamId")
                if member_id and team_id is not None:
                    team_members[int(team_id)].add(member_id)

            max_stack = max((len(m) for m in team_members.values()), default=0)
            game_start_ms = info.get("gameStartTimestamp") or info.get("gameCreation") or 0
            cache[match_id] = {
                "skip": False,
                "timestamp_ms": int(game_start_ms),
                "queue_id": queue_id,
                "stack_size": max_stack,
            }

        if idx % 20 == 0 or idx == len(missing):
            print(f"  [{idx}/{len(missing)}] fetched...")
            save_cache(cache_path, cache)

        # Stay comfortably under 100 requests per 2 minutes on personal keys.
        await asyncio.sleep(1.25)

    return cache


def summarize_period(
    summaries: List[dict],
    days: float,
) -> Dict[str, float]:
    """Count 3-, 4-, and 5-stack matches and normalize to matches/week."""
    counts = {3: 0, 4: 0, 5: 0}
    for item in summaries:
        size = int(item.get("stack_size", 0))
        if size in counts:
            counts[size] += 1

    total_3plus = sum(counts.values())
    weeks = max(days / 7.0, 1e-9)
    return {
        "days": round(days, 1),
        "weeks": round(weeks, 2),
        "c3": counts[3],
        "c4": counts[4],
        "c5": counts[5],
        "total_3plus": total_3plus,
        "r3": counts[3] / weeks,
        "r4": counts[4] / weeks,
        "r5": counts[5] / weeks,
        "r_total": total_3plus / weeks,
        "share_5": (counts[5] / total_3plus * 100.0) if total_3plus else 0.0,
    }


def _pct_delta(before: float, after: float) -> str:
    if before <= 0:
        return "n/a" if after <= 0 else "+inf"
    delta = ((after - before) / before) * 100.0
    sign = "+" if delta >= 0 else ""
    return f"{sign}{delta:.1f}%"


def print_report(
    before: Dict[str, float],
    after: Dict[str, float],
    launch_date: datetime,
    start_date: datetime,
    end_date: datetime,
) -> None:
    """Print a blog-ready Markdown comparison table."""
    print()
    print(f"## 5-Stacker LoL Impact Report (Launch: {launch_date.date()})")
    print(f"Window: {start_date.date()} to {end_date.date()}")
    print()
    print("| Metric | Before Launch | After Launch | Change |")
    print("| :--- | :---: | :---: | :---: |")
    print(f"| Window length | {before['days']:.0f} days ({before['weeks']:.1f} wks) | {after['days']:.0f} days ({after['weeks']:.1f} wks) | — |")
    print(f"| 3-stack matches (total) | {int(before['c3'])} | {int(after['c3'])} | — |")
    print(f"| 4-stack matches (total) | {int(before['c4'])} | {int(after['c4'])} | — |")
    print(f"| 5-stack matches (total) | {int(before['c5'])} | {int(after['c5'])} | — |")
    print(f"| **3-stack / week** | {before['r3']:.2f} | {after['r3']:.2f} | {_pct_delta(before['r3'], after['r3'])} |")
    print(f"| **4-stack / week** | {before['r4']:.2f} | {after['r4']:.2f} | {_pct_delta(before['r4'], after['r4'])} |")
    print(f"| **5-stack / week** | {before['r5']:.2f} | {after['r5']:.2f} | {_pct_delta(before['r5'], after['r5'])} |")
    print(f"| **All 3+ stack / week** | {before['r_total']:.2f} | {after['r_total']:.2f} | {_pct_delta(before['r_total'], after['r_total'])} |")
    print(f"| **5-stack share of 3+ games** | {before['share_5']:.1f}% | {after['share_5']:.1f}% | {after['share_5'] - before['share_5']:+.1f} pts |")
    print()


async def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare 3-, 4-, and 5-stack match rates before and after bot launch."
    )
    parser.add_argument(
        "--launch-date",
        type=parse_launch_date,
        required=True,
        help="Bot launch date in YYYY-MM-DD (UTC).",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=365,
        help="Total lookback window in days ending today (default: 365).",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_STATS_PATH,
        help="Path to league_stats.json (default: data/league_stats.json).",
    )
    parser.add_argument(
        "--region",
        default=None,
        help="Riot routing region (americas, europe, asia, sea). Defaults to RIOT_REGION or americas.",
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=DEFAULT_CACHE_PATH,
        help="Path to local match summary cache JSON.",
    )
    parser.add_argument(
        "--all-queues",
        action="store_true",
        help="Include non-Summoner's Rift queues (ARAM, Arena, URF).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to write raw summary metrics as JSON.",
    )
    args = parser.parse_args()

    _load_env_fallback(REPO_ROOT / ".env")
    api_key = os.getenv("RIOT_API_KEY", "").strip()
    if not api_key:
        print("Error: RIOT_API_KEY is not set in environment or .env.", file=sys.stderr)
        return 1

    region = (args.region or os.getenv("RIOT_REGION") or "americas").strip().lower()
    puuid_map = load_puuid_to_member(args.data)
    if not puuid_map:
        print(f"Error: No linked PUUIDs found in {args.data}.", file=sys.stderr)
        return 1

    end_date = datetime.now(tz=timezone.utc)
    start_date = end_date - timedelta(days=args.days)
    launch_date: datetime = args.launch_date

    if not (start_date < launch_date < end_date):
        print(
            f"Error: --launch-date ({launch_date.date()}) must fall between "
            f"{start_date.date()} and {end_date.date()}.",
            file=sys.stderr,
        )
        return 1

    print(
        f"Loaded {len(puuid_map)} linked PUUIDs across "
        f"{len(set(puuid_map.values()))} squad members."
    )
    print(f"Querying Riot Match-v5 ({region}) from {start_date.date()} to {end_date.date()}...")

    client = RiotAPIClient(api_key=api_key, region=region)
    try:
        match_ids = await fetch_all_match_ids(
            client,
            sorted(puuid_map.keys()),
            start_ts=int(start_date.timestamp()),
            end_ts=int(end_date.timestamp()),
        )
        print(f"Found {len(match_ids)} unique match IDs.")
        cache = await fetch_match_summaries(
            client,
            sorted(match_ids),
            puuid_map,
            cache_path=args.cache,
            summoners_rift_only=not args.all_queues,
        )
    finally:
        await client.close()

    launch_ms = int(launch_date.timestamp() * 1000)
    before_items: List[dict] = []
    after_items: List[dict] = []

    for mid in match_ids:
        item = cache.get(mid)
        if not item or item.get("skip"):
            continue
        ts_ms = int(item.get("timestamp_ms", 0))
        if ts_ms < launch_ms:
            before_items.append(item)
        else:
            after_items.append(item)

    before_days = (launch_date - start_date).total_seconds() / 86400.0
    after_days = (end_date - launch_date).total_seconds() / 86400.0

    before_summary = summarize_period(before_items, before_days)
    after_summary = summarize_period(after_items, after_days)

    print_report(before_summary, after_summary, launch_date, start_date, end_date)

    if args.json_out:
        payload = {
            "launch_date": launch_date.date().isoformat(),
            "start_date": start_date.date().isoformat(),
            "end_date": end_date.date().isoformat(),
            "summoners_rift_only": not args.all_queues,
            "before": before_summary,
            "after": after_summary,
        }
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Saved JSON summary to {args.json_out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
