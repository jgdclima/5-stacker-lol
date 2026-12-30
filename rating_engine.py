"""
Holistic, Role- and Champion-Focused Performance & Synergy Rating Engine.

Replaces raw KDA/KP heuristics with a multi-pillar evaluation model tailored to:
1. Role Responsibilities (Top, Jungle, Mid, Bot/ADC, Support)
2. Official League of Legends Wiki Champion Classes & Subclasses (7 Parent Classes,
   13 Subclasses, 19 Dual-Subclass Hybrids, and functional Specialist profiles)
   + dynamic stat-signature adaptation for future/unmapped champions.
3. Position-Specific Pairwise Synergy (Botlane, Mid+Jungle, Top+Jungle, Support+Jungle).
"""

import re
from typing import Dict, Any, List, Optional, Tuple


# --- 1. Official LoL Wiki Champion Class & Subclass Taxonomy ---
# Source: https://wiki.leagueoflegends.com/en-us/Champion_classes (Module:ChampionData/data)
# Normalized lowercase alphanumeric Riot apiname -> tuple of (primary_subclass[, secondary_subclass]).
CHAMPION_CLASS_MAP: Dict[str, Tuple[str, ...]] = {
    # Controller: Enchanters
    "janna": ("enchanter",),
    "lulu": ("enchanter",),
    "milio": ("enchanter",),
    "nami": ("enchanter",),
    "renata": ("enchanter",),
    "sona": ("enchanter",),
    "soraka": ("enchanter",),
    "taric": ("enchanter", "warden"),
    "yuumi": ("enchanter",),

    # Controller: Catchers
    "bard": ("catcher",),
    "blitzcrank": ("catcher",),
    "ivern": ("catcher",),
    "morgana": ("catcher",),
    "rakan": ("catcher",),
    "thresh": ("catcher",),
    "zyra": ("catcher",),

    # Fighter: Juggernauts
    "aatrox": ("juggernaut",),
    "darius": ("juggernaut",),
    "drmundo": ("juggernaut",),
    "garen": ("juggernaut",),
    "illaoi": ("juggernaut",),
    "mordekaiser": ("juggernaut",),
    "nasus": ("juggernaut",),
    "sett": ("juggernaut",),
    "trundle": ("juggernaut",),
    "udyr": ("juggernaut",),
    "urgot": ("juggernaut",),
    "volibear": ("juggernaut",),
    "yorick": ("juggernaut",),

    # Fighter: Divers
    "ambessa": ("diver", "skirmisher"),
    "briar": ("diver",),
    "camille": ("diver",),
    "elise": ("diver",),
    "hecarim": ("diver",),
    "irelia": ("diver",),
    "jarvaniv": ("diver",),
    "leesin": ("diver",),
    "monkeyking": ("diver",),
    "wukong": ("diver",),
    "olaf": ("diver",),
    "pantheon": ("diver",),
    "reksai": ("diver",),
    "renekton": ("diver",),
    "shyvana": ("diver",),
    "vi": ("diver",),
    "warwick": ("diver",),
    "xinzhao": ("diver",),

    # Mage: Burst
    "ahri": ("burst",),
    "annie": ("burst",),
    "aurora": ("burst", "assassin"),
    "brand": ("burst",),
    "karma": ("burst", "enchanter"),
    "leblanc": ("burst", "assassin"),
    "lissandra": ("burst",),
    "lux": ("burst", "artillery"),
    "neeko": ("burst", "catcher"),
    "orianna": ("burst",),
    "seraphine": ("burst", "enchanter"),
    "sylas": ("burst", "skirmisher"),
    "syndra": ("burst",),
    "twistedfate": ("burst",),
    "veigar": ("burst",),
    "vex": ("burst",),
    "zoe": ("burst",),

    # Mage: Battlemages
    "anivia": ("battlemage",),
    "aurelionsol": ("battlemage",),
    "cassiopeia": ("battlemage",),
    "karthus": ("battlemage",),
    "malzahar": ("battlemage",),
    "rumble": ("battlemage",),
    "ryze": ("battlemage",),
    "swain": ("battlemage",),
    "taliyah": ("battlemage",),
    "viktor": ("battlemage",),
    "vladimir": ("battlemage",),

    # Mage: Artillery
    "hwei": ("artillery",),
    "jayce": ("artillery",),
    "mel": ("artillery",),
    "velkoz": ("artillery",),
    "xerath": ("artillery",),
    "ziggs": ("artillery",),

    # Marksman
    "akshan": ("marksman", "assassin"),
    "aphelios": ("marksman",),
    "ashe": ("marksman",),
    "caitlyn": ("marksman",),
    "corki": ("marksman",),
    "draven": ("marksman",),
    "ezreal": ("marksman",),
    "jhin": ("marksman", "catcher"),
    "jinx": ("marksman",),
    "kaisa": ("marksman",),
    "kalista": ("marksman",),
    "kindred": ("marksman",),
    "kogmaw": ("marksman",),
    "lucian": ("marksman",),
    "missfortune": ("marksman",),
    "samira": ("marksman",),
    "senna": ("marksman", "enchanter"),
    "sivir": ("marksman",),
    "smolder": ("marksman",),
    "tristana": ("marksman",),
    "twitch": ("marksman",),
    "varus": ("marksman", "artillery"),
    "vayne": ("marksman",),
    "xayah": ("marksman",),
    "yunara": ("marksman",),
    "zeri": ("marksman",),

    # Slayer: Assassins
    "akali": ("assassin",),
    "diana": ("assassin", "diver"),
    "ekko": ("assassin",),
    "evelynn": ("assassin",),
    "fizz": ("assassin",),
    "kassadin": ("assassin",),
    "katarina": ("assassin",),
    "khazix": ("assassin",),
    "locke": ("assassin",),
    "naafiri": ("assassin",),
    "nocturne": ("assassin",),
    "pyke": ("assassin", "catcher"),
    "qiyana": ("assassin",),
    "rengar": ("assassin", "diver"),
    "shaco": ("assassin",),
    "talon": ("assassin",),
    "yone": ("assassin", "skirmisher"),
    "zed": ("assassin",),

    # Slayer: Skirmishers
    "belveth": ("skirmisher",),
    "fiora": ("skirmisher",),
    "gwen": ("skirmisher",),
    "jax": ("skirmisher",),
    "kayn": ("skirmisher",),
    "kled": ("skirmisher",),
    "lillia": ("skirmisher",),
    "masteryi": ("skirmisher",),
    "nilah": ("skirmisher",),
    "riven": ("skirmisher",),
    "tryndamere": ("skirmisher",),
    "viego": ("skirmisher",),
    "yasuo": ("skirmisher",),
    "zaahen": ("skirmisher",),

    # Tank: Vanguards
    "alistar": ("vanguard",),
    "amumu": ("vanguard",),
    "gragas": ("vanguard",),
    "leona": ("vanguard",),
    "malphite": ("vanguard",),
    "maokai": ("vanguard",),
    "nautilus": ("vanguard",),
    "nunu": ("vanguard",),
    "ornn": ("vanguard",),
    "rammus": ("vanguard",),
    "rell": ("vanguard",),
    "sejuani": ("vanguard",),
    "sion": ("vanguard",),
    "skarner": ("vanguard", "juggernaut"),
    "zac": ("vanguard",),

    # Tank: Wardens
    "braum": ("warden",),
    "galio": ("warden",),
    "ksante": ("warden", "skirmisher"),
    "poppy": ("warden",),
    "shen": ("warden",),
    "tahmkench": ("warden",),

    # Specialist (14 unique/unconventional kits — scored via SPECIALIST_SCORING_PROFILES)
    "azir": ("specialist",),
    "chogath": ("specialist",),
    "fiddlesticks": ("specialist",),
    "gangplank": ("specialist",),
    "gnar": ("specialist",),
    "graves": ("specialist",),
    "heimerdinger": ("specialist",),
    "kayle": ("specialist",),
    "kennen": ("specialist",),
    "nidalee": ("specialist",),
    "quinn": ("specialist",),
    "singed": ("specialist",),
    "teemo": ("specialist",),
    "zilean": ("specialist",),
}

# Functional scoring profiles for the 14 official LoL Wiki Specialist champions
# (keeps `archetype == "specialist"` as their official Wiki label while scoring each
# champion against weights that accurately reflect its actual in-game kit).
SPECIALIST_SCORING_PROFILES: Dict[str, Tuple[str, ...]] = {
    "azir": ("battlemage", "marksman"),
    "chogath": ("vanguard",),
    "fiddlesticks": ("burst", "catcher"),
    "gangplank": ("skirmisher", "artillery"),
    "gnar": ("diver", "vanguard"),
    "graves": ("marksman", "skirmisher"),
    "heimerdinger": ("battlemage",),
    "kayle": ("marksman", "enchanter"),
    "kennen": ("burst",),
    "nidalee": ("assassin",),
    "quinn": ("marksman", "assassin"),
    "singed": ("vanguard", "battlemage"),
    "teemo": ("marksman", "battlemage"),
    "zilean": ("enchanter", "burst"),
}

# Backwards-compatible primary subclass lookup (champion -> primary subclass key)
CHAMPION_ARCHETYPE_MAP: Dict[str, str] = {
    champ: classes[0] for champ, classes in CHAMPION_CLASS_MAP.items()
}

SUBCLASS_PARENT_CLASS: Dict[str, str] = {
    "enchanter": "Controller",
    "catcher": "Controller",
    "juggernaut": "Fighter",
    "diver": "Fighter",
    "burst": "Mage",
    "battlemage": "Mage",
    "artillery": "Mage",
    "marksman": "Marksman",
    "assassin": "Slayer",
    "skirmisher": "Slayer",
    "vanguard": "Tank",
    "warden": "Tank",
    "specialist": "Specialist",
}

SUBCLASS_DISPLAY_NAMES: Dict[str, str] = {
    "enchanter": "Enchanter",
    "catcher": "Catcher",
    "juggernaut": "Juggernaut",
    "diver": "Diver",
    "burst": "Burst Mage",
    "battlemage": "Battlemage",
    "artillery": "Artillery Mage",
    "marksman": "Marksman",
    "assassin": "Assassin",
    "skirmisher": "Skirmisher",
    "vanguard": "Vanguard",
    "warden": "Warden",
    "specialist": "Specialist",
}

LEGACY_ARCHETYPE_ALIASES: Dict[str, str] = {
    "bruiser": "diver",
    "tank": "vanguard",
    "mage": "burst",
    "splitpusher": "skirmisher",
}

ROLE_DEFAULT_ARCHETYPE: Dict[str, str] = {
    "Top": "juggernaut",
    "Jungle": "diver",
    "Mid": "burst",
    "Bot": "marksman",
    "Support": "catcher",
}

# 6 Core Pillars: combat, damage, objective, frontline, utility, macro_vision
ROLE_PILLAR_WEIGHTS: Dict[str, Dict[str, float]] = {
    "Top": {
        "combat": 0.22,
        "damage": 0.20,
        "objective": 0.20,
        "frontline": 0.22,
        "utility": 0.08,
        "macro_vision": 0.08,
    },
    "Jungle": {
        "combat": 0.22,
        "damage": 0.14,
        "objective": 0.30,
        "frontline": 0.12,
        "utility": 0.12,
        "macro_vision": 0.10,
    },
    "Mid": {
        "combat": 0.26,
        "damage": 0.32,
        "objective": 0.12,
        "frontline": 0.06,
        "utility": 0.12,
        "macro_vision": 0.12,
    },
    "Bot": {
        "combat": 0.26,
        "damage": 0.36,
        "objective": 0.14,
        "frontline": 0.04,
        "utility": 0.06,
        "macro_vision": 0.14,
    },
    "Support": {
        "combat": 0.20,
        "damage": 0.08,
        "objective": 0.08,
        "frontline": 0.12,
        "utility": 0.28,
        "macro_vision": 0.24,
    },
}

ARCHETYPE_PILLAR_WEIGHTS: Dict[str, Dict[str, float]] = {
    "enchanter": {
        "combat": 0.18,
        "damage": 0.04,
        "objective": 0.06,
        "frontline": 0.06,
        "utility": 0.40,
        "macro_vision": 0.26,
    },
    "catcher": {
        "combat": 0.20,
        "damage": 0.08,
        "objective": 0.08,
        "frontline": 0.12,
        "utility": 0.30,
        "macro_vision": 0.22,
    },
    "juggernaut": {
        "combat": 0.22,
        "damage": 0.22,
        "objective": 0.24,
        "frontline": 0.20,
        "utility": 0.05,
        "macro_vision": 0.07,
    },
    "diver": {
        "combat": 0.26,
        "damage": 0.22,
        "objective": 0.18,
        "frontline": 0.18,
        "utility": 0.09,
        "macro_vision": 0.07,
    },
    "burst": {
        "combat": 0.26,
        "damage": 0.36,
        "objective": 0.10,
        "frontline": 0.04,
        "utility": 0.12,
        "macro_vision": 0.12,
    },
    "battlemage": {
        "combat": 0.24,
        "damage": 0.34,
        "objective": 0.12,
        "frontline": 0.10,
        "utility": 0.10,
        "macro_vision": 0.10,
    },
    "artillery": {
        "combat": 0.22,
        "damage": 0.40,
        "objective": 0.12,
        "frontline": 0.02,
        "utility": 0.10,
        "macro_vision": 0.14,
    },
    "marksman": {
        "combat": 0.26,
        "damage": 0.38,
        "objective": 0.14,
        "frontline": 0.02,
        "utility": 0.04,
        "macro_vision": 0.16,
    },
    "assassin": {
        "combat": 0.36,
        "damage": 0.32,
        "objective": 0.11,
        "frontline": 0.04,
        "utility": 0.07,
        "macro_vision": 0.10,
    },
    "skirmisher": {
        "combat": 0.28,
        "damage": 0.28,
        "objective": 0.22,
        "frontline": 0.10,
        "utility": 0.04,
        "macro_vision": 0.08,
    },
    "vanguard": {
        "combat": 0.18,
        "damage": 0.08,
        "objective": 0.14,
        "frontline": 0.34,
        "utility": 0.18,
        "macro_vision": 0.08,
    },
    "warden": {
        "combat": 0.16,
        "damage": 0.06,
        "objective": 0.10,
        "frontline": 0.28,
        "utility": 0.26,
        "macro_vision": 0.14,
    },
    "specialist": {
        "combat": 0.22,
        "damage": 0.22,
        "objective": 0.16,
        "frontline": 0.12,
        "utility": 0.14,
        "macro_vision": 0.14,
    },
}

# Expected Damage Per Minute (DPM) benchmark by official subclass
ARCHETYPE_DPM_BENCHMARK: Dict[str, float] = {
    "artillery": 800.0,
    "marksman": 780.0,
    "battlemage": 780.0,
    "burst": 740.0,
    "assassin": 680.0,
    "skirmisher": 680.0,
    "juggernaut": 620.0,
    "diver": 600.0,
    "specialist": 600.0,
    "vanguard": 420.0,
    "warden": 320.0,
    "catcher": 320.0,
    "enchanter": 240.0,
}

# Expected CS Per Minute benchmark by role
ROLE_CSPM_BENCHMARK: Dict[str, float] = {
    "Top": 6.8,
    "Jungle": 5.8,
    "Mid": 7.0,
    "Bot": 7.2,
    "Support": 1.2,
}

# Expected Vision Score Per Minute benchmark by role
ROLE_VSPM_BENCHMARK: Dict[str, float] = {
    "Top": 0.75,
    "Jungle": 1.05,
    "Mid": 0.80,
    "Bot": 0.75,
    "Support": 2.10,
}


def normalize_champion_key(champion_name: str) -> str:
    """Normalizes a champion name (e.g. 'Kai\\'Sa' -> 'kaisa', 'Jarvan IV' -> 'jarvaniv')."""
    if not champion_name:
        return ""
    return re.sub(r"[^a-z0-9]", "", champion_name.lower())


def normalize_archetype_key(archetype: str) -> str:
    """Normalizes legacy or raw archetype strings to official LoL Wiki subclass keys."""
    if not archetype:
        return "diver"
    key = archetype.strip().lower()
    return LEGACY_ARCHETYPE_ALIASES.get(key, key)


def get_champion_subclasses(
    champion_name: str,
    role: str = "Flex",
    pdata: Optional[dict] = None,
) -> Tuple[str, ...]:
    """
    Resolves a champion's official LoL Wiki subclass tuple (1 or 2 subclasses),
    with dynamic stat-signature fallback for unknown/future champions.
    """
    norm = normalize_champion_key(champion_name)
    classes = CHAMPION_CLASS_MAP.get(norm)
    if classes:
        return classes

    # Dynamic inference from match stats if champion isn't in static registry
    if pdata:
        heal_shield = pdata.get("heal_shield", 0) or pdata.get("effective_heal_shield", 0)
        mitigated = pdata.get("damage_mitigated", 0)
        turret_dmg = pdata.get("turret_damage", 0)
        cc_score = pdata.get("cc_score", 0)
        if role == "Support" and heal_shield >= 4000:
            return ("enchanter",)
        if role == "Support" and mitigated >= 20000 and cc_score >= 20:
            return ("warden",)
        if role == "Support" and cc_score >= 25:
            return ("catcher",)
        if turret_dmg >= 8000:
            return ("skirmisher",)
        if mitigated >= 25000 and pdata.get("damage", 0) < 20000:
            return ("vanguard",)

    return (ROLE_DEFAULT_ARCHETYPE.get(role, "diver"),)


def get_champion_archetype(champion_name: str, role: str = "Flex", pdata: Optional[dict] = None) -> str:
    """Returns a champion's primary official LoL Wiki subclass key."""
    return get_champion_subclasses(champion_name, role, pdata)[0]


def get_scoring_subclasses(
    champion_name: str,
    role: str = "Flex",
    pdata: Optional[dict] = None,
) -> Tuple[str, ...]:
    """
    Returns the functional subclass profile(s) used to weight pillars & benchmarks.
    For the 14 official Specialist champions, resolves SPECIALIST_SCORING_PROFILES;
    for all other champions, returns their official Wiki subclass tuple.
    """
    norm = normalize_champion_key(champion_name)
    subclasses = get_champion_subclasses(champion_name, role, pdata)
    if subclasses[0] == "specialist" and norm in SPECIALIST_SCORING_PROFILES:
        return SPECIALIST_SCORING_PROFILES[norm]
    return subclasses


def format_archetype_label(
    primary: str,
    secondary: Optional[str] = None,
    scoring_subclasses: Optional[Tuple[str, ...]] = None,
) -> str:
    """Formats a human-readable subclass label (e.g. 'Warden', 'Enchanter/Warden', 'Specialist (Vanguard)')."""
    p_key = normalize_archetype_key(primary)
    p_name = SUBCLASS_DISPLAY_NAMES.get(p_key, p_key.capitalize())
    if p_key == "specialist" and scoring_subclasses:
        profile_names = "/".join(
            SUBCLASS_DISPLAY_NAMES.get(s, s.capitalize()) for s in scoring_subclasses
        )
        return f"Specialist ({profile_names})"
    if secondary:
        s_key = normalize_archetype_key(secondary)
        s_name = SUBCLASS_DISPLAY_NAMES.get(s_key, s_key.capitalize())
        return f"{p_name}/{s_name}"
    return p_name


def _blend_subclass_weights(subclasses: Tuple[str, ...]) -> Dict[str, float]:
    """
    Blends pillar weights for 1 or 2 subclasses (60% primary + 40% secondary for hybrids).
    """
    p_key = normalize_archetype_key(subclasses[0]) if subclasses else "diver"
    w1 = ARCHETYPE_PILLAR_WEIGHTS.get(p_key, ARCHETYPE_PILLAR_WEIGHTS["diver"])
    if len(subclasses) < 2:
        return dict(w1)
    s_key = normalize_archetype_key(subclasses[1])
    w2 = ARCHETYPE_PILLAR_WEIGHTS.get(s_key, w1)
    return {
        pillar: (w1.get(pillar, 0.15) * 0.60) + (w2.get(pillar, 0.15) * 0.40)
        for pillar in ("combat", "damage", "objective", "frontline", "utility", "macro_vision")
    }


def _blend_dpm_benchmark(subclasses: Tuple[str, ...]) -> float:
    """Computes expected DPM benchmark (60% primary + 40% secondary for hybrids)."""
    p_key = normalize_archetype_key(subclasses[0]) if subclasses else "diver"
    d1 = ARCHETYPE_DPM_BENCHMARK.get(p_key, 600.0)
    if len(subclasses) < 2:
        return d1
    s_key = normalize_archetype_key(subclasses[1])
    d2 = ARCHETYPE_DPM_BENCHMARK.get(s_key, d1)
    return round((d1 * 0.60) + (d2 * 0.40), 1)


def _clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, val))


def _ratio_score(val: float, target: float, max_mult: float = 1.6) -> float:
    """Maps a metric against its role/archetype benchmark onto a 0-100 scale."""
    if target <= 0:
        return 50.0
    ratio = val / target
    if ratio <= 1.0:
        return _clamp(ratio * 78.0)
    extra = (ratio - 1.0) / max(0.1, (max_mult - 1.0))
    return _clamp(78.0 + extra * 22.0)


def rating_to_grade(score: float) -> str:
    """Converts a 0-100 holistic rating into a readable letter tier."""
    if score >= 88.0:
        return "S+"
    if score >= 80.0:
        return "S"
    if score >= 73.0:
        return "A+"
    if score >= 65.0:
        return "A"
    if score >= 55.0:
        return "B"
    if score >= 45.0:
        return "C"
    return "F"


def _signed_diff_score(diff: float, scale: float, center: float = 65.0) -> float:
    """Maps a signed opponent differential (e.g. gold/XP/damage diff) onto 0-100 around `center`."""
    if scale <= 0:
        return center
    normalized = max(-1.5, min(1.5, diff / scale))
    return _clamp(center + normalized * 23.0, 15.0, 100.0)


def score_player_in_match(
    role: str,
    pdata: dict,
    match_context: Optional[dict] = None,
) -> Dict[str, Any]:
    """
    Computes a holistic 0-100 game-impact performance score for a single participant,
    blending Role weights (55%) and Champion Subclass weights (45%).

    Incorporates Match-v5 opponent differentials, gold efficiency, team-relative objective
    shares, uptime loss (`time_spent_dead`), and Match-v5 Timeline causality (laning diffs
    at 10m/15m, objective-converting takedowns, early roams, comeback plays, trade deaths,
    and enemy-objective-costly deaths) when available, while gracefully adapting to minimal
    historical or manual match records.
    """
    ctx = match_context or {}
    lineup = ctx.get("lineup", {})
    duration_min = float(ctx.get("duration_min") or pdata.get("duration_min") or 30.0)
    duration_min = max(10.0, duration_min)
    is_win = (ctx.get("result") == "WIN")
    tl = pdata.get("timeline") if isinstance(pdata.get("timeline"), dict) else {}
    team_objectives = ctx.get("team_objectives") if isinstance(ctx.get("team_objectives"), dict) else {}

    # Normalize role suffixes (e.g. Flex_2 -> Flex) for benchmark lookup
    base_role = role.split("_", 1)[0] if "_" in role else role

    champion = pdata.get("champion", "Unknown")
    subclasses = get_champion_subclasses(champion, base_role, pdata)
    archetype = subclasses[0]
    secondary_archetype = subclasses[1] if len(subclasses) > 1 else None
    scoring_subclasses = get_scoring_subclasses(champion, base_role, pdata)
    scoring_primary = scoring_subclasses[0]
    parent_class = SUBCLASS_PARENT_CLASS.get(archetype, "Fighter")
    archetype_label = format_archetype_label(archetype, secondary_archetype, scoring_subclasses)

    kills = int(pdata.get("kills", 0))
    deaths = int(pdata.get("deaths", 0))
    assists = int(pdata.get("assists", 0))
    damage = int(pdata.get("damage", 0))
    cs = int(pdata.get("cs", 0))
    vision = int(pdata.get("vision", 0))
    gold_earned = int(pdata.get("gold_earned", 0))

    # Timeline causal signals (0 when timeline absent)
    trade_deaths = int(tl.get("trade_deaths", 0))
    obj_conv_takedowns = int(tl.get("objective_converting_takedowns", 0))
    early_roam_td = int(tl.get("early_roam_takedowns", 0))
    deficit_td = int(tl.get("deficit_takedowns", 0))
    pre_obj_deaths = int(tl.get("pre_objective_deaths", 0))
    pre_bldg_deaths = int(tl.get("pre_building_deaths", 0))
    shutdown_earned = int(tl.get("shutdown_gold_earned", 0))
    shutdown_given = int(tl.get("shutdown_gold_given", 0))
    late_deaths = int(tl.get("late_deaths", 0))

    # Team totals for relative share computation
    if lineup:
        team_kills = sum(int(p.get("kills", 0)) for p in lineup.values() if isinstance(p, dict))
        team_damage = sum(int(p.get("damage", 0)) for p in lineup.values() if isinstance(p, dict))
        team_taken = sum(int(p.get("damage_taken", 0)) for p in lineup.values() if isinstance(p, dict))
        team_gold = sum(int(p.get("gold_earned", 0)) for p in lineup.values() if isinstance(p, dict))
    else:
        team_kills = max(1, kills + assists)
        team_damage = max(1, damage * 4)
        team_taken = 0
        team_gold = 0

    # Game-pace factor (keeps clean low-kill macro wins from being penalized vs. bloody fiestas)
    total_match_kills = int(ctx.get("total_match_kills", 0))
    pace_factor = 1.0
    if total_match_kills > 0:
        kills_per_min = total_match_kills / duration_min
        pace_factor = max(0.80, min(1.20, kills_per_min / 1.5))

    # Trade-adjusted deaths: "worth" deaths that win a teamfight/objective count half as harshly
    effective_deaths = max(0.0, deaths - 0.5 * min(deaths, trade_deaths))

    # --- Pillar 1: Combat & Clutch Playmaking ---
    kda = (kills + assists) / max(1.0, effective_deaths)
    kp = float(pdata.get("kill_participation") or ((kills + assists) / max(1, team_kills)))
    kp = min(1.0, kp)
    solo_kills = int(pdata.get("solo_kills", 0))
    outnumbered_kills = int(pdata.get("outnumbered_kills", 0))
    bounty_gold = float(pdata.get("bounty_gold", 0) or shutdown_earned)
    roam_kills_early = int(pdata.get("roam_kills_early", 0))
    takedowns_early = int(pdata.get("takedowns_early", 0))
    first_blood = bool(pdata.get("first_blood_contrib", False))

    kda_sub = _ratio_score(kda, target=3.2, max_mult=2.5)
    kp_target = 0.58 if base_role in ("Jungle", "Support", "Mid") else 0.48
    kp_sub = _ratio_score(kp, target=kp_target, max_mult=1.45)

    time_spent_dead = int(pdata.get("time_spent_dead", 0))
    if time_spent_dead > 0:
        dead_pct = time_spent_dead / (duration_min * 60.0)
        survival_sub = _clamp(100.0 - max(0.0, dead_pct - 0.02) * 420.0, 20.0, 100.0)
    else:
        survival_sub = _clamp(100.0 - (effective_deaths / (duration_min / 5.0)) * 24.0, 25.0, 100.0)

    playmaking_bonus = min(
        16.0,
        solo_kills * 3.0
        + outnumbered_kills * 4.0
        + obj_conv_takedowns * 2.5
        + deficit_td * 2.0
        + min(4.0, bounty_gold / 250.0)
        + (2.5 if first_blood else 0.0)
        + min(4.0, (early_roam_td + roam_kills_early) * 1.5 + max(0, takedowns_early - 1) * 0.8),
    )

    kill_share = kills / max(1, team_kills)
    carry_kill_bonus = (
        min(4.0, kill_share * 12.0)
        if scoring_primary in (
            "marksman", "assassin", "skirmisher", "burst", "battlemage",
            "artillery", "juggernaut", "diver", "specialist",
        )
        else 0.0
    )

    combat_score = _clamp(
        (kda_sub * 0.36) + (kp_sub * 0.42) + (survival_sub * 0.22) + playmaking_bonus + carry_kill_bonus
    )

    # --- Pillar 2: Damage & Gold Efficiency ---
    has_damage = damage > 0 or team_damage > 0
    if has_damage:
        dpm = damage / duration_min
        dpm_target = _blend_dpm_benchmark(scoring_subclasses) * pace_factor
        dpm_sub = _ratio_score(dpm, target=dpm_target, max_mult=1.7)

        dmg_share = float(pdata.get("team_damage_pct") or (damage / max(1, team_damage)))
        if scoring_primary in ("marksman", "burst", "battlemage", "artillery", "assassin"):
            share_target = 0.24
        elif scoring_primary == "skirmisher":
            share_target = 0.20
        elif scoring_primary in ("juggernaut", "diver", "specialist"):
            share_target = 0.18
        else:
            share_target = 0.10
        share_sub = _ratio_score(dmg_share, target=share_target, max_mult=1.6)

        eff_sub: Optional[float] = None
        if gold_earned > 0:
            if team_gold > 0 and dmg_share > 0:
                gold_share = gold_earned / max(1, team_gold)
                eff_target = 1.12 if scoring_primary in ("marksman", "burst", "battlemage", "artillery", "assassin") else (
                    0.95 if scoring_primary in ("skirmisher", "juggernaut", "diver", "specialist") else 0.65
                )
                eff_sub = _ratio_score(dmg_share / max(0.05, gold_share), target=eff_target, max_mult=1.65)
            else:
                dmg_per_1k_gold = damage / max(1.0, gold_earned / 1000.0)
                dpg_target = 1900.0 if scoring_primary in ("marksman", "burst", "battlemage", "artillery", "assassin") else (
                    1600.0 if scoring_primary in ("skirmisher", "juggernaut", "diver", "specialist") else 1000.0
                )
                eff_sub = _ratio_score(dmg_per_1k_gold, target=dpg_target, max_mult=1.75)

        opp_dmg_diff = pdata.get("opp_damage_diff")
        opp_dmg_sub = (
            _signed_diff_score(float(opp_dmg_diff), scale=max(4000.0, dpm_target * duration_min * 0.30))
            if isinstance(opp_dmg_diff, (int, float))
            else None
        )

        if eff_sub is not None and opp_dmg_sub is not None:
            damage_score = _clamp(dpm_sub * 0.35 + share_sub * 0.25 + eff_sub * 0.25 + opp_dmg_sub * 0.15)
        elif eff_sub is not None:
            damage_score = _clamp(dpm_sub * 0.42 + share_sub * 0.30 + eff_sub * 0.28)
        elif opp_dmg_sub is not None:
            damage_score = _clamp(dpm_sub * 0.45 + share_sub * 0.35 + opp_dmg_sub * 0.20)
        else:
            damage_score = _clamp(dpm_sub * 0.60 + share_sub * 0.40)
    else:
        damage_score = -1.0

    # --- Pillar 3: Objective & Structural Impact ---
    turret_dmg = int(pdata.get("turret_damage", 0))
    obj_dmg = int(pdata.get("objective_damage", 0))
    turret_takedowns = int(pdata.get("turret_takedowns", 0))
    turret_plates = int(pdata.get("turret_plates", 0))
    dragons = int(pdata.get("dragon_takedowns", 0))
    barons = int(pdata.get("baron_takedowns", 0))
    heralds = int(pdata.get("rift_herald_takedowns", 0))
    grubs = int(pdata.get("void_monster_kills", 0))
    steals = int(pdata.get("objectives_stolen", 0))
    first_tower = bool(pdata.get("first_tower_contrib", False))

    has_objectives = any(x > 0 for x in (turret_dmg, obj_dmg, turret_takedowns, dragons, barons, heralds, grubs, steals)) or first_tower
    has_riot_obj_fields = bool(pdata.get("has_riot_objective_fields", False))
    is_summoners_rift = ctx.get("is_summoners_rift", True)
    if has_objectives or (has_riot_obj_fields and is_summoners_rift):
        is_structural_focus = scoring_primary in ("juggernaut", "skirmisher")
        struct_raw = turret_dmg + (turret_takedowns * 1500) + (turret_plates * 600) + (2200 if first_tower else 0)
        struct_pts = _ratio_score(
            struct_raw,
            target=5500.0 if is_structural_focus else 3800.0,
            max_mult=2.0,
        )
        team_towers = int(team_objectives.get("towers", 0))
        if team_towers >= 2:
            tower_share_sub = _ratio_score(
                turret_takedowns / team_towers,
                target=0.45 if (is_structural_focus or base_role in ("Top", "Bot")) else 0.30,
                max_mult=1.6,
            )
            struct_pts = _clamp(struct_pts * 0.65 + tower_share_sub * 0.35)

        monster_pts = _ratio_score(
            obj_dmg + (dragons * 3500) + (barons * 5000) + (heralds * 3000) + (grubs * 1200) + (steals * 6000),
            target=18000.0 if base_role == "Jungle" else 6500.0,
            max_mult=1.9,
        )
        team_epics = (
            int(team_objectives.get("dragons", 0))
            + int(team_objectives.get("barons", 0))
            + int(team_objectives.get("heralds", 0))
        )
        if team_epics >= 2:
            player_epics = dragons + barons + heralds
            epic_share_sub = _ratio_score(
                player_epics / team_epics,
                target=0.75 if base_role == "Jungle" else 0.45,
                max_mult=1.35,
            )
            monster_pts = _clamp(monster_pts * 0.55 + epic_share_sub * 0.45)

        conversion_bonus = min(10.0, obj_conv_takedowns * 2.5)

        if base_role == "Jungle":
            objective_score = _clamp(monster_pts * 0.72 + struct_pts * 0.28 + conversion_bonus)
        elif is_structural_focus or base_role == "Top":
            objective_score = _clamp(struct_pts * 0.72 + monster_pts * 0.28 + conversion_bonus)
        else:
            objective_score = _clamp(struct_pts * 0.55 + monster_pts * 0.45 + conversion_bonus)
    else:
        objective_score = -1.0

    # --- Pillar 4: Frontline & Durability ---
    dmg_taken = int(pdata.get("damage_taken", 0))
    dmg_mitigated = int(pdata.get("damage_mitigated", 0))
    taken_pct = float(pdata.get("damage_taken_pct") or (dmg_taken / max(1, team_taken) if team_taken > 0 else 0.0))

    has_frontline = (dmg_taken > 0 or dmg_mitigated > 0) or bool(pdata.get("has_riot_frontline_fields", False))
    if has_frontline:
        mit_per_min = dmg_mitigated / duration_min
        mit_target = 900.0 if scoring_primary in ("vanguard", "warden", "juggernaut", "diver") else 450.0
        mit_sub = _ratio_score(mit_per_min, target=mit_target, max_mult=2.0)
        taken_sub = _ratio_score(taken_pct, target=0.24 if base_role in ("Top", "Jungle") else 0.16, max_mult=1.6)
        tank_efficiency = _ratio_score((dmg_taken + dmg_mitigated) / max(1.0, effective_deaths), target=9500.0, max_mult=2.0)
        frontline_score = _clamp(mit_sub * 0.45 + taken_sub * 0.25 + tank_efficiency * 0.30)
    else:
        frontline_score = -1.0

    # --- Pillar 5: Utility, Crowd Control & Team Enablement ---
    cc_score = float(pdata.get("cc_score", 0))
    heal_shield = float(pdata.get("effective_heal_shield", 0) or pdata.get("heal_shield", 0))
    ally_saves = int(pdata.get("save_ally_from_death", 0))
    immob_kills = int(pdata.get("immobilize_and_kill_with_ally", 0))
    pick_kills = int(pdata.get("pick_kill_with_ally", 0))
    knock_kills = int(pdata.get("knock_into_team_kills", 0))

    has_utility = any(x > 0 for x in (cc_score, heal_shield, ally_saves, immob_kills, pick_kills, knock_kills))
    if has_utility:
        cc_sub = _ratio_score(
            cc_score / duration_min,
            target=1.1 if scoring_primary in ("catcher", "vanguard", "warden") else 0.65,
            max_mult=2.0,
        )
        hs_sub = _ratio_score(
            heal_shield / duration_min,
            target=320.0 if scoring_primary == "enchanter" else (160.0 if scoring_primary == "warden" else 90.0),
            max_mult=2.0,
        )
        setup_raw = (
            immob_kills * 1.5
            + pick_kills * 1.5
            + knock_kills * 2.5
            + ally_saves * 3.0
            + early_roam_td * 1.5
            + assists * 0.5
        )
        setup_sub = _ratio_score(setup_raw, target=14.0, max_mult=1.8)
        if scoring_primary == "enchanter":
            utility_score = _clamp(hs_sub * 0.50 + setup_sub * 0.35 + cc_sub * 0.15)
        elif scoring_primary == "warden":
            utility_score = _clamp(setup_sub * 0.40 + cc_sub * 0.35 + hs_sub * 0.25)
        elif scoring_primary in ("catcher", "vanguard"):
            utility_score = _clamp(cc_sub * 0.45 + setup_sub * 0.40 + hs_sub * 0.15)
        else:
            utility_score = _clamp(setup_sub * 0.50 + cc_sub * 0.35 + hs_sub * 0.15)
    elif base_role == "Support" or assists > 0:
        utility_score = _clamp(_ratio_score(assists / (duration_min / 10.0), target=4.5, max_mult=1.8) * 0.65 + kp_sub * 0.35)
    else:
        utility_score = -1.0

    # --- Pillar 6: Map Control, Laning Agency & Economy ---
    has_macro = (cs > 0 or vision > 0 or gold_earned > 0 or bool(tl))
    if has_macro:
        cspm = cs / duration_min
        vspm = vision / duration_min
        cspm_sub = _ratio_score(cspm, target=ROLE_CSPM_BENCHMARK.get(base_role, 6.0), max_mult=1.45)
        vspm_sub = _ratio_score(vspm, target=ROLE_VSPM_BENCHMARK.get(base_role, 0.85), max_mult=1.65)

        vis_adv = float(pdata.get("vision_adv_lane_opp", 0.0))
        opp_vis_diff = pdata.get("opp_vision_diff")
        river_pink = float(pdata.get("river_pink_coverage", 0.0))
        early_wards_cleared = int(pdata.get("ward_takedowns_early", 0))
        vision_impact_bonus = 0.0
        if vis_adv != 0.0:
            vision_impact_bonus += max(-6.0, min(10.0, vis_adv * 16.0))
        elif isinstance(opp_vis_diff, (int, float)):
            vision_impact_bonus += max(-6.0, min(10.0, (opp_vis_diff / max(8.0, duration_min * 0.4)) * 6.0))
        if river_pink > 0:
            vision_impact_bonus += min(8.0, river_pink * 22.0)
        if early_wards_cleared >= 3 or int(pdata.get("wards_killed", 0)) >= 5 or int(pdata.get("control_wards_placed", 0)) >= 3:
            vision_impact_bonus += 4.0
        vision_sub = _clamp(vspm_sub + vision_impact_bonus)

        agency_components: List[float] = []
        gd15 = tl.get("gold_diff_15")
        gd10 = tl.get("gold_diff_10")
        xp15 = tl.get("xp_diff_15")
        xp10 = tl.get("xp_diff_10")
        if isinstance(gd15, (int, float)):
            agency_components.append(_signed_diff_score(float(gd15), scale=1200.0))
        elif isinstance(gd10, (int, float)):
            agency_components.append(_signed_diff_score(float(gd10), scale=800.0))
        if isinstance(xp15, (int, float)):
            agency_components.append(_signed_diff_score(float(xp15), scale=1100.0))
        elif isinstance(xp10, (int, float)):
            agency_components.append(_signed_diff_score(float(xp10), scale=700.0))

        opp_gold_diff = pdata.get("opp_gold_diff")
        if isinstance(opp_gold_diff, (int, float)):
            agency_components.append(_signed_diff_score(float(opp_gold_diff), scale=2200.0))

        max_lvl_lead = int(pdata.get("max_level_lead", 0))
        enemy_jng_cs = int(pdata.get("enemy_jungle_cs", 0))
        if base_role == "Jungle" and enemy_jng_cs > 0:
            agency_components.append(_ratio_score(enemy_jng_cs, target=12.0, max_mult=2.0))

        lane_adv_bonus = 0.0
        if pdata.get("laning_gold_xp_advantage"):
            lane_adv_bonus += 5.0
        if max_lvl_lead >= 2:
            lane_adv_bonus += min(5.0, max_lvl_lead * 1.8)
        if float(pdata.get("max_cs_advantage", 0)) >= 25.0:
            lane_adv_bonus += 3.0
        if early_roam_td > 0 or roam_kills_early > 0:
            lane_adv_bonus += min(8.0, (early_roam_td + roam_kills_early) * 3.0)

        if agency_components:
            agency_sub = _clamp((sum(agency_components) / len(agency_components)) + lane_adv_bonus)
            if base_role == "Support":
                macro_vision_score = _clamp(vision_sub * 0.65 + agency_sub * 0.35)
            else:
                macro_vision_score = _clamp(agency_sub * 0.38 + vision_sub * 0.34 + cspm_sub * 0.28)
        else:
            if base_role == "Support":
                macro_vision_score = _clamp(vision_sub * 0.85 + cspm_sub * 0.15 + lane_adv_bonus)
            else:
                macro_vision_score = _clamp(cspm_sub * 0.50 + vision_sub * 0.50 + lane_adv_bonus)
    else:
        macro_vision_score = -1.0

    # --- Combine Pillars via 55% Role + 45% Champion Subclass Weights (60/40 for Hybrids) ---
    role_w = ROLE_PILLAR_WEIGHTS.get(base_role, ROLE_PILLAR_WEIGHTS["Mid"])
    arch_w = _blend_subclass_weights(scoring_subclasses)

    raw_pillars = {
        "combat": combat_score,
        "damage": damage_score,
        "objective": objective_score,
        "frontline": frontline_score,
        "utility": utility_score,
        "macro_vision": macro_vision_score,
    }

    weighted_sum = 0.0
    active_weight_total = 0.0
    role_weighted_sum = 0.0
    role_weight_total = 0.0
    arch_weighted_sum = 0.0
    arch_weight_total = 0.0
    active_pillars = {}
    raw_active_weights = {}

    for p_name, p_val in raw_pillars.items():
        if p_val < 0:
            continue
        rw = role_w.get(p_name, 0.15)
        aw = arch_w.get(p_name, 0.15)
        blended_w = (rw * 0.55) + (aw * 0.45)
        weighted_sum += p_val * blended_w
        active_weight_total += blended_w
        role_weighted_sum += p_val * rw
        role_weight_total += rw
        arch_weighted_sum += p_val * aw
        arch_weight_total += aw
        active_pillars[p_name] = round(p_val, 1)
        raw_active_weights[p_name] = blended_w

    base_score = (weighted_sum / active_weight_total) if active_weight_total > 0 else combat_score
    role_base = (role_weighted_sum / role_weight_total) if role_weight_total > 0 else base_score
    arch_base = (arch_weighted_sum / arch_weight_total) if arch_weight_total > 0 else base_score
    norm_weights = {
        k: round((w / active_weight_total), 4) if active_weight_total > 0 else 0.0
        for k, w in raw_active_weights.items()
    }

    # Context-aware death liability penalty:
    # Trade-adjusted excess death rate + targeted enemy-objective/building throw penalty.
    deaths_per_10m = deaths / (duration_min / 10.0)
    eff_deaths_per_10m = effective_deaths / (duration_min / 10.0)
    death_penalty = 0.0
    if eff_deaths_per_10m > 2.0:
        excess_rate = eff_deaths_per_10m - 2.0
        if scoring_primary in ("marksman", "burst", "artillery", "assassin"):
            mult = 5.0
        elif scoring_primary in ("battlemage", "skirmisher", "specialist"):
            mult = 4.0
        else:
            mult = 3.2
        death_penalty = min(11.0, excess_rate * mult)

    eff_pre_obj = min(deaths, pre_obj_deaths)
    eff_pre_bldg = min(deaths, pre_bldg_deaths)
    throw_penalty = 0.0
    if eff_pre_obj > 0 or eff_pre_bldg > 0:
        throw_penalty += min(7.0, eff_pre_obj * 2.5 + eff_pre_bldg * 1.2)
    if shutdown_given >= 500 and min(deaths, late_deaths) >= 1:
        throw_penalty += min(3.0, (shutdown_given / 500.0) * 1.2)
    total_death_penalty = min(15.0, death_penalty + throw_penalty)

    impact_bonus = min(3.5, obj_conv_takedowns * 0.7 + deficit_td * 0.6)

    outcome_adj = 2.5 if is_win else -1.5
    raw_final_score = _clamp(base_score - total_death_penalty + impact_bonus + outcome_adj, 15.0, 99.5)
    final_score = round(raw_final_score, 1)
    role_score = round(_clamp(role_base - total_death_penalty + impact_bonus + outcome_adj, 15.0, 99.5), 1)
    archetype_score = round(_clamp(arch_base - total_death_penalty + impact_bonus + outcome_adj, 15.0, 99.5), 1)

    # Compute ranked highlight badge candidates (used for single-player & team-unique assignment)
    max_team_turret_dmg = max(
        (int(p.get("turret_damage", 0) or 0) for p in lineup.values() if isinstance(p, dict)),
        default=0,
    )
    pos_candidates, struggle_candidates, neutral_fallback = _score_player_highlight_candidates(
        role=base_role,
        archetype=scoring_primary,
        pdata=pdata,
        pillars=active_pillars,
        kda=kda,
        kp=kp,
        duration_min=duration_min,
        deaths_per_10m=deaths_per_10m,
        dmg_share=float(pdata.get("team_damage_pct") or (damage / max(1, team_damage))) if has_damage else 0.0,
        taken_pct=float(pdata.get("damage_taken_pct") or (dmg_taken / max(1, team_taken) if team_taken > 0 else 0.0)) if has_frontline else 0.0,
        final_score=final_score,
        is_win=is_win,
        max_team_turret_dmg=max_team_turret_dmg,
    )
    highlight = _pick_single_player_highlight(pos_candidates, struggle_candidates, neutral_fallback, final_score)

    coaching = _build_match_coaching_diagnostics(
        role=base_role,
        archetype=scoring_primary,
        scoring_subclasses=scoring_subclasses,
        pdata=pdata,
        duration_min=duration_min,
        team_kills=team_kills,
        kp=kp,
        kp_target=kp_target,
        deaths_per_10m=deaths_per_10m,
        death_penalty=death_penalty,
        throw_penalty=throw_penalty,
        impact_bonus=impact_bonus,
        outcome_adj=outcome_adj,
        active_pillars=active_pillars,
        norm_weights=norm_weights,
        final_score=final_score,
        highlight=highlight,
    )

    return {
        "rating": final_score,
        "raw_rating": raw_final_score,
        "role_rating": role_score,
        "archetype_rating": archetype_score,
        "grade": rating_to_grade(final_score),
        "archetype": archetype,
        "secondary_archetype": secondary_archetype,
        "parent_class": parent_class,
        "archetype_label": archetype_label,
        "highlight": highlight,
        "highlight_candidates": {
            "positive": pos_candidates,
            "struggle": struggle_candidates,
            "fallback": neutral_fallback,
        },
        "pillars": active_pillars,
        "short_tip": coaching["short_tip"],
        "coaching": coaching,
    }


_DAMAGE_SUBCLASSES = (
    "marksman", "burst", "battlemage", "artillery",
    "assassin", "skirmisher", "juggernaut", "diver", "specialist",
)

# Canonical highlight badge catalog shared with export_dashboard.py and the web dashboard.
HIGHLIGHT_BADGE_CATALOG: List[Dict[str, str]] = [
    # Positive Standout Badges (13)
    {"name": "Objective Thief", "category": "positive", "icon": "🎯", "description": "Stole Baron, Dragon, or another epic monster."},
    {"name": "Untouchable", "category": "positive", "icon": "👻", "description": "0 deaths with 5+ takedowns (rating 55+)."},
    {"name": "Clutch Guardian", "category": "positive", "icon": "🫶", "description": "Saved allies from death 2+ times (rating 55+)."},
    {"name": "Ace in Defeat", "category": "positive", "icon": "💎", "description": "Earned a 78+ rating in a loss."},
    {"name": "Lane Bully", "category": "positive", "icon": "🥊", "description": "3+ solo kills or dominant CS/gold laning lead."},
    {"name": "Playmaker", "category": "positive", "icon": "⚡", "description": "10+ pick/CC kills, or high CC/min with 55%+ KP."},
    {"name": "Siege Master", "category": "positive", "icon": "🏰", "description": "10k+ turret dmg, or top turret dmg (5k+) & 3+ turrets."},
    {"name": "Objective Commander", "category": "positive", "icon": "🐉", "description": "3+ epic monsters with 15k+ obj dmg (or Jungle)."},
    {"name": "Hypercarry DPS", "category": "positive", "icon": "🔥", "description": "Damage pillar ≥ 82 and 3.5+ KDA on a damage subclass."},
    {"name": "Unkillable Frontline", "category": "positive", "icon": "🛡️", "description": "Frontline pillar ≥ 82 with ≤ 2.2 deaths/10m."},
    {"name": "Peel & Enchanter Carry", "category": "positive", "icon": "✨", "description": "6k+ heal/shield (or 220+/min on Support/Enchanter/Warden)."},
    {"name": "Vision Oracle", "category": "positive", "icon": "👁️", "description": "Support with vision pillar ≥ 82 and 2.2+ vision/min."},
    {"name": "Map Omnipresence", "category": "positive", "icon": "🌐", "description": "70%+ kill participation with 2.5+ KDA."},
    # Banter / Struggle Badges (8)
    {"name": "Backpack", "category": "struggle", "icon": "🎒", "description": "Won the game with a rating below 55."},
    {"name": "Carry Abandoner", "category": "struggle", "icon": "🏃", "description": "Roaming Support in a loss while Bot struggled (< 55)."},
    {"name": "Free Ward Hoarder", "category": "struggle", "icon": "📦", "description": "Support with under 1.35 vision score/min."},
    {"name": "Limit Tester", "category": "struggle", "icon": "🎲", "description": "Rating < 55 with 2.8+ deaths/10m and 18%+ dmg share."},
    {"name": "Damage Sponge", "category": "struggle", "icon": "🧽", "description": "Rating < 55 with 2.5+ deaths/10m and high dmg taken."},
    {"name": "Grey Screen Tourist", "category": "struggle", "icon": "💀", "description": "Rating < 55 with 2.8+ deaths/10m."},
    {"name": "AFK Farming", "category": "struggle", "icon": "🌾", "description": "Rating < 55 with < 35% KP and 5.5+ CS/min (non-Support)."},
    {"name": "Pacifist", "category": "struggle", "icon": "🕊️", "description": "Rating < 55 on a damage subclass with < 13% dmg share."},
    # Neutral Fallback Badges (2)
    {"name": "Solid Contributor", "category": "neutral", "icon": "✅", "description": "Rating 65+ without a standout feat."},
    {"name": "One Teammate of All Time", "category": "neutral", "icon": "😐", "description": "Rating 55–64 without a standout or struggle badge."},
]


def _score_player_highlight_candidates(
    role: str,
    archetype: str,
    pdata: dict,
    pillars: Dict[str, float],
    kda: float,
    kp: float,
    duration_min: float = 30.0,
    deaths_per_10m: float = 0.0,
    dmg_share: float = 0.0,
    taken_pct: float = 0.0,
    final_score: float = 65.0,
    is_win: bool = True,
    max_team_turret_dmg: int = 0,
) -> Tuple[List[Tuple[float, str]], List[Tuple[float, str]], str]:
    """
    Evaluates all qualifying positive standout badges and banter struggle badges for a player,
    scoring each by how far above threshold the player went (weighted by role/subclass fit).
    Returns (positive_candidates, struggle_candidates, neutral_fallback).
    """
    pos: List[Tuple[float, str]] = []
    struggle: List[Tuple[float, str]] = []

    kills = int(pdata.get("kills", 0) or 0)
    deaths = int(pdata.get("deaths", 0) or 0)
    assists = int(pdata.get("assists", 0) or 0)
    damage = int(pdata.get("damage", 0) or 0)
    cs = int(pdata.get("cs", 0) or 0)
    vision = int(pdata.get("vision", 0) or 0)
    turret_dmg = int(pdata.get("turret_damage", 0) or 0)
    turret_td = int(pdata.get("turret_takedowns", 0) or 0)
    obj_dmg = int(pdata.get("objective_damage", 0) or 0)
    epics = int(pdata.get("dragon_takedowns", 0) or 0) + int(pdata.get("baron_takedowns", 0) or 0)
    steals = int(pdata.get("objectives_stolen", 0) or 0)
    heal_shield = float(pdata.get("effective_heal_shield", 0) or pdata.get("heal_shield", 0) or 0.0)
    ally_saves = int(pdata.get("save_ally_from_death", 0) or 0)
    solo_kills = int(pdata.get("solo_kills", 0) or 0)
    lane_adv = float(pdata.get("laning_gold_xp_advantage", 0) or 0.0)
    max_cs_adv = float(pdata.get("max_cs_advantage", 0) or 0.0)
    cc_score = float(pdata.get("cc_score", 0) or 0.0)
    play_kills = int(pdata.get("immobilize_and_kill_with_ally", 0) or 0) + int(pdata.get("pick_kill_with_ally", 0) or 0)

    cspm = cs / max(10.0, duration_min)
    vspm = vision / max(10.0, duration_min)
    cc_per_min = cc_score / max(10.0, duration_min)
    hs_per_min = heal_shield / max(10.0, duration_min)

    # --- Positive Standout Badges (only eligible if player had at least an average game >= 55) ---
    if final_score >= 55.0:
        # 1. True Feats
        if steals >= 1:
            pos.append((115.0 + steals * 15.0, "Objective Thief"))

        if deaths == 0 and (kills + assists) >= 5:
            pos.append((105.0 + min(20.0, (kills + assists) * 1.2), "Untouchable"))

        if ally_saves >= 2:
            fit = 8.0 if archetype in ("warden", "enchanter") or role == "Support" else 0.0
            pos.append((96.0 + ally_saves * 8.0 + fit, "Clutch Guardian"))

        if not is_win and final_score >= 78.0:
            pos.append((94.0 + (final_score - 78.0) * 1.8, "Ace in Defeat"))

        # 2. Playstyle Badges
        if solo_kills >= 3 or (lane_adv >= 1000 and max_cs_adv >= 20) or max_cs_adv >= 35:
            score = 84.0 + solo_kills * 5.0 + min(12.0, max(0.0, max_cs_adv - 15.0) * 0.4)
            if role in ("Top", "Mid"):
                score += 4.0
            pos.append((score, "Lane Bully"))

        if play_kills >= 10 or (cc_per_min >= 1.4 and kp >= 0.55):
            fit = 6.0 if archetype in ("catcher", "vanguard", "warden") or role in ("Support", "Jungle") else 0.0
            score = 82.0 + max(0.0, play_kills - 8) * 1.8 + max(0.0, cc_per_min - 1.1) * 8.0 + fit
            pos.append((score, "Playmaker"))

        is_top_turret = (turret_dmg > 0 and turret_dmg >= max_team_turret_dmg)
        if turret_dmg >= 10000 or (turret_dmg >= 5000 and is_top_turret and turret_td >= 3):
            fit = 8.0 if archetype in ("juggernaut", "skirmisher") or role == "Top" else 0.0
            score = 82.0 + min(18.0, (turret_dmg - 5000) / 600.0) + fit
            pos.append((score, "Siege Master"))

        if epics >= 3 and (obj_dmg >= 15000 or role == "Jungle"):
            fit = 8.0 if role == "Jungle" else 0.0
            score = 83.0 + (epics - 2) * 5.0 + min(12.0, obj_dmg / 3500.0) + fit
            pos.append((score, "Objective Commander"))

        # 3. Refined Core Badges
        dmg_pillar = pillars.get("damage", 0.0)
        if dmg_pillar >= 82.0 and kda >= 3.5 and archetype in _DAMAGE_SUBCLASSES:
            fit = 6.0 if archetype in ("marksman", "burst", "battlemage", "artillery", "assassin", "skirmisher") else 2.0
            score = 84.0 + (dmg_pillar - 82.0) * 1.1 + min(8.0, (kda - 3.5) * 1.5) + fit
            pos.append((score, "Hypercarry DPS"))

        front_pillar = pillars.get("frontline", 0.0)
        if front_pillar >= 82.0 and deaths_per_10m <= 2.2:
            fit = 8.0 if archetype in ("vanguard", "warden", "juggernaut", "diver") else 0.0
            score = 83.0 + (front_pillar - 82.0) * 1.1 + max(0.0, 2.2 - deaths_per_10m) * 4.0 + fit
            pos.append((score, "Unkillable Frontline"))

        if heal_shield >= 6000 or (hs_per_min >= 220.0 and (role == "Support" or archetype in ("enchanter", "warden"))):
            fit = 8.0 if archetype in ("enchanter", "warden") or role == "Support" else 0.0
            score = 84.0 + min(18.0, max(0.0, heal_shield - 4500.0) / 700.0) + fit
            pos.append((score, "Peel & Enchanter Carry"))

        vis_pillar = pillars.get("macro_vision", 0.0)
        if role == "Support" and vis_pillar >= 82.0 and vspm >= 2.2:
            score = 84.0 + (vis_pillar - 82.0) * 1.0 + min(10.0, (vspm - 2.2) * 6.0)
            pos.append((score, "Vision Oracle"))

        if kp >= 0.70 and kda >= 2.5:
            fit = 5.0 if role in ("Jungle", "Support", "Mid") else 0.0
            score = 80.0 + (kp - 0.70) * 60.0 + min(6.0, (kda - 2.5) * 1.2) + fit
            pos.append((score, "Map Omnipresence"))

    # --- Banter Struggle Badges ---
    if role == "Support" and vision > 0 and vspm < 1.35 and (final_score < 60.0 or not pos):
        struggle.append((88.0 + (1.35 - vspm) * 20.0, "Free Ward Hoarder"))

    if final_score < 55.0:
        if is_win:
            struggle.append((95.0 + (55.0 - final_score) * 0.8, "Backpack"))
        if deaths_per_10m >= 2.8 and dmg_share >= 0.18:
            struggle.append((90.0 + (deaths_per_10m - 2.8) * 8.0 + (dmg_share - 0.18) * 30.0, "Limit Tester"))
        if deaths_per_10m >= 2.5 and (taken_pct >= 0.24 or pillars.get("frontline", 0.0) >= 65.0):
            struggle.append((89.0 + (deaths_per_10m - 2.5) * 7.0 + max(0.0, taken_pct - 0.20) * 40.0, "Damage Sponge"))
        if deaths_per_10m >= 2.8:
            struggle.append((86.0 + (deaths_per_10m - 2.8) * 10.0, "Grey Screen Tourist"))
        if role != "Support" and kp < 0.35 and cspm >= 5.5:
            struggle.append((85.0 + (0.35 - kp) * 40.0 + (cspm - 5.5) * 3.0, "AFK Farming"))
        if archetype in _DAMAGE_SUBCLASSES and damage > 0 and dmg_share < 0.13:
            struggle.append((84.0 + (0.13 - dmg_share) * 100.0, "Pacifist"))

    pos.sort(key=lambda x: x[0], reverse=True)
    struggle.sort(key=lambda x: x[0], reverse=True)

    # Neutral fallbacks
    if final_score >= 65.0:
        neutral_fallback = "Solid Contributor"
    elif final_score >= 55.0:
        neutral_fallback = "One Teammate of All Time"
    else:
        if is_win:
            neutral_fallback = "Backpack"
        elif deaths >= 5:
            neutral_fallback = "Grey Screen Tourist"
        else:
            neutral_fallback = "Limit Tester"

    return pos, struggle, neutral_fallback


def _pick_single_player_highlight(
    pos_candidates: List[Tuple[float, str]],
    struggle_candidates: List[Tuple[float, str]],
    neutral_fallback: str,
    final_score: float,
) -> str:
    if final_score >= 55.0 and pos_candidates:
        return pos_candidates[0][1]
    if struggle_candidates:
        return struggle_candidates[0][1]
    return neutral_fallback


def _determine_player_highlight(
    role: str,
    archetype: str,
    pdata: dict,
    pillars: Dict[str, float],
    kda: float,
    kp: float,
) -> str:
    """Backwards-compatible single-player highlight resolver."""
    pos, struggle, fallback = _score_player_highlight_candidates(
        role=role,
        archetype=archetype,
        pdata=pdata,
        pillars=pillars,
        kda=kda,
        kp=kp,
    )
    return _pick_single_player_highlight(pos, struggle, fallback, final_score=65.0)


def evaluate_match_lineup_and_mvp(record: dict) -> Tuple[str, float, Dict[str, Any]]:
    """
    Scores every participant in `record['lineup']`, attaches `rating`, `grade`,
    `archetype`, `highlight`, `short_tip`, and `coaching` to each lineup entry,
    enforces per-match uniqueness for positive standout badges across teammates,
    and selects the `@LOLers` squad member with the highest holistic rating as Match MVP.
    """
    lineup = record.get("lineup", {})
    is_win = (record.get("result") == "WIN")
    duration_min = max(10.0, float(record.get("duration_min") or 30.0))
    best_mvp = record.get("mvp") or "Squad"
    best_score = -1.0
    best_key = None
    eval_by_role: Dict[str, Dict[str, Any]] = {}

    for role, pdata in lineup.items():
        if not isinstance(pdata, dict):
            continue
        eval_res = score_player_in_match(role, pdata, record)
        eval_by_role[role] = eval_res
        pdata["rating"] = eval_res["rating"]
        pdata["role_rating"] = eval_res.get("role_rating", eval_res["rating"])
        pdata["archetype_rating"] = eval_res.get("archetype_rating", eval_res["rating"])
        pdata["grade"] = eval_res["grade"]
        pdata["archetype"] = eval_res["archetype"]
        if eval_res.get("secondary_archetype"):
            pdata["secondary_archetype"] = eval_res["secondary_archetype"]
        else:
            pdata.pop("secondary_archetype", None)
        pdata["parent_class"] = eval_res.get("parent_class", "Fighter")
        pdata["archetype_label"] = eval_res.get("archetype_label", eval_res["archetype"].capitalize())
        pdata["highlight"] = eval_res["highlight"]
        pdata["short_tip"] = eval_res["short_tip"]
        pdata["coaching"] = eval_res["coaching"]

        if pdata.get("is_squad", True):
            kills = int(pdata.get("kills", 0) or 0)
            deaths = int(pdata.get("deaths", 0) or 0)
            assists = int(pdata.get("assists", 0) or 0)
            kda_val = (kills + assists) / max(1, deaths)
            kp_val = float(pdata.get("kill_participation", 0.0) or 0.0)
            dmg_val = float(pdata.get("damage", 0) or 0)
            tiebreak_key = (
                eval_res["rating"],
                eval_res.get("raw_rating", eval_res["rating"]),
                kda_val,
                kp_val,
                dmg_val,
                -deaths,
            )
            if best_key is None or tiebreak_key > best_key:
                best_key = tiebreak_key
                best_score = eval_res["rating"]
                best_mvp = pdata.get("player", best_mvp)

    # --- Team-level highlight badge resolution ---
    # 1. Inject cross-role 'Carry Abandoner' for Support on a loss when Bot lane suffered
    #    while Support roamed heavily (high KP/picks/vision).
    sup_data = lineup.get("Support")
    bot_data = lineup.get("Bot")
    if (
        not is_win
        and isinstance(sup_data, dict)
        and isinstance(bot_data, dict)
        and "Support" in eval_by_role
        and "Bot" in eval_by_role
    ):
        bot_rating = float(eval_by_role["Bot"].get("rating", 65.0))
        sup_rating = float(eval_by_role["Support"].get("rating", 65.0))
        sup_kp = float(sup_data.get("kill_participation", 0.0) or 0.0)
        sup_picks = int(sup_data.get("pick_kill_with_ally", 0) or 0)
        sup_vspm = float(sup_data.get("vision", 0) or 0) / duration_min
        roamed_heavily = (sup_kp >= 0.55 or sup_picks >= 4 or sup_vspm >= 1.8)
        if bot_rating < 55.0 and roamed_heavily and (sup_rating < 65.0 or (sup_rating - bot_rating) >= 12.0):
            hc = eval_by_role["Support"].get("highlight_candidates")
            if hc is not None:
                hc["struggle"].append((92.0 + (55.0 - bot_rating) * 0.6, "Carry Abandoner"))
                hc["struggle"].sort(key=lambda x: x[0], reverse=True)

    # 2. Enforce uniqueness for positive standout badges across squad teammates
    #    (higher candidate score wins the badge; runner-up falls back to 2nd-best badge).
    #    Struggle badges and neutral fallbacks are allowed to repeat across teammates.
    squad_roles = [
        r for r, p in lineup.items()
        if isinstance(p, dict) and p.get("is_squad", True) and r in eval_by_role
    ]
    all_pos_bids: List[Tuple[float, str, str]] = []
    for r in squad_roles:
        ev = eval_by_role[r]
        hc = ev.get("highlight_candidates") or {}
        if float(ev.get("rating", 0.0)) >= 55.0:
            for sc, bname in hc.get("positive", []):
                all_pos_bids.append((sc, r, bname))
    all_pos_bids.sort(key=lambda x: x[0], reverse=True)

    assigned_highlight: Dict[str, str] = {}
    claimed_positive: set = set()
    for sc, r, bname in all_pos_bids:
        if r in assigned_highlight or bname in claimed_positive:
            continue
        assigned_highlight[r] = bname
        claimed_positive.add(bname)

    for r in squad_roles:
        ev = eval_by_role[r]
        hc = ev.get("highlight_candidates") or {}
        if r in assigned_highlight:
            final_hl = assigned_highlight[r]
        elif hc.get("struggle"):
            final_hl = hc["struggle"][0][1]
        else:
            final_hl = hc.get("fallback", ev.get("highlight", "Solid Contributor"))

        pdata = lineup[r]
        if pdata.get("highlight") != final_hl:
            pdata["highlight"] = final_hl
            if isinstance(pdata.get("short_tip"), str) and pdata["short_tip"].startswith("✓ Clean game — "):
                pdata["short_tip"] = f"✓ Clean game — {final_hl}"
                if isinstance(pdata.get("coaching"), dict):
                    pdata["coaching"]["short_tip"] = pdata["short_tip"]

    record["mvp"] = best_mvp
    if best_score > 0:
        record["mvp_rating"] = round(best_score, 1)
    return best_mvp, best_score, lineup


# --- 2. Holistic Pair Synergy Rating Model ---

def compute_holistic_pair_synergy(
    role_a: str,
    role_b: str,
    pair_entry: dict,
    match_instances: List[Tuple[dict, dict, dict]],
) -> Dict[str, Any]:
    """
    Computes a holistic 0-100 pairwise synergy score, tier, and descriptive tag
    for `(role_a, role_b)` using:
      1. Bayesian-dampened Win Rate (42%)
      2. Role & Champion-Adjusted Individual Performance Ratings of both partners (24%)
      3. Position-Pair Specific Coordination & Map Impact (14%)
      4. Combined Duo KDA & Survival Efficiency (20%)
    """
    games = pair_entry["games"]
    wins = pair_entry["wins"]
    raw_win_rate = (wins / games) * 100.0 if games > 0 else 0.0
    combined_kda = (pair_entry["total_kills"] + pair_entry["total_assists"]) / max(1, pair_entry["total_deaths"])

    # 1. Bayesian Win Rate Component (0-100), dampened for small sample sizes (< 5 games)
    confidence = min(1.0, games / 5.0)
    weighted_wr = (raw_win_rate * confidence) + (50.0 * (1.0 - confidence))

    # 2. Individual Holistic Ratings + Pair-Specific Coordination across games played together
    ratings_a = []
    ratings_b = []
    coord_scores = []

    for match, pa, pb in match_instances:
        ra = pa.get("rating")
        if ra is None:
            ra = score_player_in_match(role_a, pa, match)["rating"]
        rb = pb.get("rating")
        if rb is None:
            rb = score_player_in_match(role_b, pb, match)["rating"]
        ratings_a.append(float(ra))
        ratings_b.append(float(rb))

        coord_scores.append(_score_pair_coordination_in_match(role_a, role_b, pa, pb, match))

    avg_rating_a = sum(ratings_a) / len(ratings_a) if ratings_a else 65.0
    avg_rating_b = sum(ratings_b) / len(ratings_b) if ratings_b else 65.0
    raw_duo_rating = (avg_rating_a + avg_rating_b) / 2.0

    # Dampen performance & coordination toward a 62.0 baseline for < 3 games so 1-game samples stay in A Tier
    perf_conf = min(1.0, games / 3.0)
    dampened_duo_rating = (raw_duo_rating * perf_conf) + (62.0 * (1.0 - perf_conf))

    raw_coord = sum(coord_scores) / len(coord_scores) if coord_scores else 65.0
    dampened_coord = (raw_coord * perf_conf) + (62.0 * (1.0 - perf_conf))

    # 4. KDA efficiency component (0-100)
    kda_norm = (min(combined_kda, 6.0) / 6.0) * 100.0

    # Combine all 4 dimensions
    synergy_score = round(
        _clamp(
            (weighted_wr * 0.42)
            + (dampened_duo_rating * 0.24)
            + (dampened_coord * 0.14)
            + (kda_norm * 0.20),
            0.0,
            100.0,
        ),
        1,
    )

    tier = "S Tier" if synergy_score >= 80.0 else ("A Tier" if synergy_score >= 65.0 else "B Tier")
    tag = _determine_pair_synergy_tag(role_a, role_b, raw_win_rate, combined_kda, raw_duo_rating, raw_coord)

    return {
        "synergy_score": synergy_score,
        "tier": tier,
        "tag": tag,
        "avg_duo_rating": round(raw_duo_rating, 1),
        "coordination_score": round(raw_coord, 1),
    }


def _score_pair_coordination_in_match(
    role_a: str,
    role_b: str,
    pa: dict,
    pb: dict,
    match: dict,
) -> float:
    """Evaluates position-pair specific coordination metrics within a single match."""
    lineup = match.get("lineup", {})
    duration_min = max(10.0, float(match.get("duration_min") or 30.0))
    team_kills = sum(int(p.get("kills", 0)) for p in lineup.values() if isinstance(p, dict)) or 1

    ka = int(pa.get("kills", 0)) + int(pa.get("assists", 0))
    kb = int(pb.get("kills", 0)) + int(pb.get("assists", 0))
    avg_kp = min(1.0, ((ka + kb) / 2.0) / team_kills)
    kp_score = _ratio_score(avg_kp, target=0.52, max_mult=1.45)

    picks_and_cc = (
        int(pa.get("immobilize_and_kill_with_ally", 0))
        + int(pb.get("immobilize_and_kill_with_ally", 0))
        + int(pa.get("pick_kill_with_ally", 0))
        + int(pb.get("pick_kill_with_ally", 0))
    )
    setup_score = _ratio_score(picks_and_cc, target=8.0, max_mult=2.0) if picks_and_cc > 0 else kp_score

    roles = {role_a, role_b}
    if roles == {"Bot", "Support"}:
        adc = pa if role_a == "Bot" else pb
        sup = pb if role_a == "Bot" else pa
        adc_dpm = int(adc.get("damage", 0)) / duration_min
        sup_vis = int(sup.get("vision", 0)) / duration_min
        sup_peel = float(sup.get("effective_heal_shield", 0) or sup.get("heal_shield", 0)) + int(sup.get("cc_score", 0)) * 120.0
        bot_carry_sub = _ratio_score(adc_dpm, target=720.0, max_mult=1.6) if adc.get("damage") else kp_score
        sup_vis_sub = _ratio_score(sup_vis, target=1.8, max_mult=1.6) if sup.get("vision") else kp_score
        peel_sub = _ratio_score(sup_peel / duration_min, target=220.0, max_mult=1.8) if sup_peel > 0 else sup_vis_sub
        return _clamp(kp_score * 0.35 + bot_carry_sub * 0.30 + sup_vis_sub * 0.20 + peel_sub * 0.15)

    if roles == {"Mid", "Jungle"}:
        jng = pa if role_a == "Jungle" else pb
        objectives = (
            int(jng.get("dragon_takedowns", 0)) * 2
            + int(jng.get("void_monster_kills", 0))
            + int(jng.get("rift_herald_takedowns", 0)) * 2
            + int(jng.get("baron_takedowns", 0)) * 3
        )
        obj_sub = _ratio_score(objectives, target=5.0, max_mult=1.8) if objectives > 0 else kp_score
        return _clamp(kp_score * 0.45 + setup_score * 0.30 + obj_sub * 0.25)

    if roles == {"Top", "Jungle"}:
        top = pa if role_a == "Top" else pb
        jng = pb if role_a == "Top" else pa
        topside_pressure = (
            int(top.get("turret_takedowns", 0)) * 2
            + int(jng.get("rift_herald_takedowns", 0)) * 2
            + int(jng.get("void_monster_kills", 0))
        )
        pressure_sub = _ratio_score(topside_pressure, target=4.0, max_mult=1.8) if topside_pressure > 0 else kp_score
        return _clamp(kp_score * 0.40 + setup_score * 0.30 + pressure_sub * 0.30)

    if roles == {"Support", "Jungle"}:
        comb_vspm = (int(pa.get("vision", 0)) + int(pb.get("vision", 0))) / duration_min
        vis_sub = _ratio_score(comb_vspm, target=2.8, max_mult=1.6) if (pa.get("vision") or pb.get("vision")) else kp_score
        return _clamp(vis_sub * 0.40 + kp_score * 0.35 + setup_score * 0.25)

    return _clamp(kp_score * 0.60 + setup_score * 0.40)


def _determine_pair_synergy_tag(
    role_a: str,
    role_b: str,
    raw_win_rate: float,
    combined_kda: float,
    avg_duo_rating: float,
    coord_score: float,
) -> str:
    roles = {role_a, role_b}
    if avg_duo_rating >= 76.0 and raw_win_rate >= 60.0:
        if roles == {"Bot", "Support"}:
            return "2v8 Bot Kingdom"
        if roles == {"Mid", "Jungle"}:
            return "Map Terror 2v2"
        if roles == {"Top", "Jungle"}:
            return "Topside Raidbosses"
        if roles == {"Support", "Jungle"}:
            return "Vision & Roam Lords"
    if combined_kda >= 4.0:
        return "Lethal Core"
    if coord_score >= 74.0 or raw_win_rate >= 60.0:
        return "Objective Anchors"
    if avg_duo_rating >= 68.0:
        return "High-Impact Duo"
    return "Developing Chemistry"


# --- 3. Deterministic Performance-Improvement Coaching Engine ---

PILLAR_LABELS: Dict[str, str] = {
    "combat": "Combat & KDA",
    "damage": "Damage Output",
    "objective": "Objectives & Turrets",
    "frontline": "Frontline & Survivability",
    "utility": "Utility & Setup",
    "macro_vision": "CS, Vision & Macro",
}


def _build_match_coaching_diagnostics(
    role: str,
    archetype: str,
    pdata: dict,
    duration_min: float,
    team_kills: int,
    kp: float,
    kp_target: float,
    deaths_per_10m: float,
    death_penalty: float,
    outcome_adj: float,
    active_pillars: Dict[str, float],
    norm_weights: Dict[str, float],
    final_score: float,
    highlight: str,
    scoring_subclasses: Optional[Tuple[str, ...]] = None,
    throw_penalty: float = 0.0,
    impact_bonus: float = 0.0,
) -> Dict[str, Any]:
    """
    Produces a deterministic, transparent per-match coaching breakdown showing:
    - Exact pillar contributions vs. 65.0 baseline
    - Exact death liability penalty & outcome adjustment
    - Ranked improvement levers (summary + optional Match-v5 timeline signals)
    - Compact 1-line Discord cue (`short_tip`)
    """
    pillar_impacts = []
    for pk, pscore in active_pillars.items():
        w = norm_weights.get(pk, 0.0)
        pillar_impacts.append({
            "pillar": pk,
            "label": PILLAR_LABELS.get(pk, pk),
            "score": round(pscore, 1),
            "weight_pct": round(w * 100.0, 1),
            "impact_vs_avg": round((pscore - 65.0) * w, 1),
        })
    pillar_impacts.sort(key=lambda x: x["impact_vs_avg"])

    levers: List[Dict[str, Any]] = []

    # 1. Excess deaths penalty (exact rating drain)
    if death_penalty >= 1.5:
        pen_r = round(death_penalty, 1)
        levers.append({
            "key": "excess_deaths",
            "category": "Survivability",
            "title": "Cut Excess Deaths",
            "observed": f"{deaths_per_10m:.1f} deaths / 10m",
            "target": "<= 2.0 deaths / 10m",
            "est_rating_gain": pen_r,
            "severity": "high" if pen_r >= 5.0 else "medium",
            "detail": f"Died {deaths_per_10m:.1f}/10m (threshold 2.0/10m), directly costing -{pen_r} rating pts.",
            "short_cue": f"↑ Cut deaths ({deaths_per_10m:.1f}/10m, -{pen_r} pts)",
        })

    # 2. CS/min gap (non-Support when CS data is present)
    cs = int(pdata.get("cs", 0))
    if role != "Support" and cs > 0:
        cspm = cs / duration_min
        cs_target = ROLE_CSPM_BENCHMARK.get(role, 6.0)
        if cspm < cs_target * 0.85:
            gap_ratio = (cs_target - cspm) / max(1.0, cs_target)
            est_gain = round(min(9.0, max(1.5, gap_ratio * 24.0 * max(0.12, norm_weights.get("macro_vision", 0.16)))), 1)
            levers.append({
                "key": "low_cspm",
                "category": "Economy & Farming",
                "title": "Raise CS/min",
                "observed": f"{cspm:.1f} CS/m",
                "target": f"{cs_target:.1f} CS/m ({role})",
                "est_rating_gain": est_gain,
                "severity": "high" if cspm < cs_target * 0.72 else "medium",
                "detail": f"Farmed {cspm:.1f} CS/min vs. {cs_target:.1f} {role} benchmark — catch side waves between fights.",
                "short_cue": f"↑ CS/m ({cspm:.1f} vs {cs_target:.1f})",
            })

    # 3. Vision/min & Control Wards
    vision = int(pdata.get("vision", 0))
    v_target = ROLE_VSPM_BENCHMARK.get(role, 0.85)
    if vision > 0 or pdata.get("wards_placed", 0) > 0:
        vspm = vision / duration_min
        if vspm < v_target * 0.78:
            gap_ratio = (v_target - vspm) / max(0.5, v_target)
            est_gain = round(min(8.5, max(1.5, gap_ratio * 22.0 * max(0.14, norm_weights.get("macro_vision", 0.16)))), 1)
            levers.append({
                "key": "low_vision",
                "category": "Vision Control",
                "title": "Boost Vision Score",
                "observed": f"{vspm:.2f} vis/m",
                "target": f"{v_target:.2f} vis/m ({role})",
                "est_rating_gain": est_gain,
                "severity": "high" if (role == "Support" or vspm < v_target * 0.6) else "medium",
                "detail": f"Vision score {vspm:.2f}/min vs. {v_target:.2f}/min {role} target — drop wards before objective setups.",
                "short_cue": f"↑ Vision ({vspm:.2f} vs {v_target:.2f}/m)",
            })
        elif duration_min >= 20.0 and int(pdata.get("control_wards_placed", 0)) == 0 and int(pdata.get("wards_placed", 0)) > 0:
            levers.append({
                "key": "no_control_wards",
                "category": "Vision Control",
                "title": "Buy Control Wards",
                "observed": "0 control wards",
                "target": ">= 2 control wards",
                "est_rating_gain": 2.0,
                "severity": "low",
                "detail": f"Placed 0 control wards in a {duration_min:.0f}-minute game; denying river vision unlocks objective setups.",
                "short_cue": "↑ Buy control wards (0 placed)",
            })

    # 4. Damage Output (for damage-dealing subclasses)
    damage = int(pdata.get("damage", 0))
    if damage > 0 and archetype in (
        "marksman", "burst", "battlemage", "artillery",
        "assassin", "skirmisher", "juggernaut", "diver", "specialist",
    ):
        dpm = damage / duration_min
        dpm_target = _blend_dpm_benchmark(scoring_subclasses) if scoring_subclasses else ARCHETYPE_DPM_BENCHMARK.get(archetype, 600.0)
        if dpm < dpm_target * 0.78:
            gap_ratio = (dpm_target - dpm) / max(100.0, dpm_target)
            est_gain = round(min(9.5, max(1.8, gap_ratio * 26.0 * max(0.15, norm_weights.get("damage", 0.22)))), 1)
            levers.append({
                "key": "low_dpm",
                "category": "Damage Output",
                "title": "Increase Damage Share",
                "observed": f"{dpm:.0f} DPM",
                "target": f"{dpm_target:.0f} DPM ({archetype})",
                "est_rating_gain": est_gain,
                "severity": "high" if dpm < dpm_target * 0.62 else "medium",
                "detail": f"Dealt {dpm:.0f} DPM vs. {dpm_target:.0f} {archetype} target — look for safer poke/uptime in skirmishes.",
                "short_cue": f"↑ DPM ({dpm:.0f} vs {dpm_target:.0f})",
            })

    # 5. Kill Participation / Fight Presence
    if team_kills >= 8 and kp < kp_target * 0.75:
        kp_pct = round(kp * 100)
        kp_t_pct = round(kp_target * 100)
        est_gain = round(min(7.0, max(1.5, (kp_target - kp) * 20.0 * max(0.15, norm_weights.get("combat", 0.20)))), 1)
        levers.append({
            "key": "low_kp",
            "category": "Map Presence",
            "title": "Join More Teamfights",
            "observed": f"{kp_pct}% KP",
            "target": f"{kp_t_pct}% KP ({role})",
            "est_rating_gain": est_gain,
            "severity": "medium",
            "detail": f"Kill participation was {kp_pct}% vs. {kp_t_pct}% {role} target — sync rotations with squad skirmishes.",
            "short_cue": f"↑ Fight presence ({kp_pct}% vs {kp_t_pct}% KP)",
        })

    # 6. Objective / Structural Pressure
    obj_score = active_pillars.get("objective", -1.0)
    if obj_score >= 0 and obj_score < 52.0 and (role in ("Jungle", "Top") or archetype in ("juggernaut", "skirmisher")):
        est_gain = round(min(7.5, max(1.5, (65.0 - obj_score) * max(0.14, norm_weights.get("objective", 0.18)))), 1)
        levers.append({
            "key": "low_objectives",
            "category": "Objectives & Turrets",
            "title": "Convert Objective Pressure",
            "observed": f"{obj_score:.0f}/100 pillar",
            "target": ">= 65/100 pillar",
            "est_rating_gain": est_gain,
            "severity": "medium",
            "detail": f"Objective/turret pressure scored {obj_score:.0f}/100 — prioritize dragon/herald setups or side-lane plates.",
            "short_cue": f"↑ Objective pressure ({obj_score:.0f}/100)",
        })

    # 7. Timeline-powered diagnostics (when Match-v5 Timeline data is present)
    tl = pdata.get("timeline") if isinstance(pdata.get("timeline"), dict) else None
    if tl:
        gd15 = tl.get("gold_diff_15")
        csd15 = tl.get("cs_diff_15")
        if (isinstance(gd15, (int, float)) and gd15 <= -800) or (
            role != "Support" and isinstance(csd15, (int, float)) and csd15 <= -15
        ):
            if isinstance(gd15, (int, float)) and gd15 <= -800:
                obs_str = f"{int(gd15):+d}g @15m"
                cue_str = f"↑ Early lane ({int(gd15):+d}g @15m)"
                sev = "high" if gd15 <= -1500 else "medium"
                gain = round(min(6.5, max(2.0, abs(gd15) / 350.0)), 1)
            else:
                obs_str = f"{int(csd15):+d} CS @15m"
                cue_str = f"↑ Early lane ({int(csd15):+d} CS @15m)"
                sev = "high" if csd15 <= -25 else "medium"
                gain = round(min(5.5, max(1.8, abs(csd15) / 6.0)), 1)
            levers.append({
                "key": "lane_deficit_15",
                "category": "Laning Phase (0–15m)",
                "title": "Tighten Early Laning",
                "observed": obs_str,
                "target": "Even or ahead @15m",
                "est_rating_gain": gain,
                "severity": sev,
                "detail": f"Fell behind lane opponent by {obs_str}; focus on wave control and early recall timings.",
                "short_cue": cue_str,
            })

        pre_obj = int(tl.get("pre_objective_deaths", 0))
        if pre_obj >= 2:
            levers.append({
                "key": "pre_obj_deaths",
                "category": "Objective Timing",
                "title": "Avoid Pre-Objective Deaths",
                "observed": f"{pre_obj} deaths <60s pre-obj",
                "target": "0 pre-objective deaths",
                "est_rating_gain": round(min(6.0, pre_obj * 2.2), 1),
                "severity": "high" if pre_obj >= 3 else "medium",
                "detail": f"Died {pre_obj} times within 60s before an epic monster — avoid face-checking or overextending on spawn timers.",
                "short_cue": f"↑ Pre-obj discipline ({pre_obj} deaths)",
            })

        late_d = int(tl.get("late_deaths", 0))
        if late_d >= 2:
            levers.append({
                "key": "late_deaths",
                "category": "Late-Game Positioning",
                "title": "Protect Late-Game Life",
                "observed": f"{late_d} deaths after 25m",
                "target": "<= 1 late death",
                "est_rating_gain": round(min(6.0, late_d * 2.0), 1),
                "severity": "high" if late_d >= 3 else "medium",
                "detail": f"Recorded {late_d} deaths past 25 minutes — late picks swing Baron/Soul fights.",
                "short_cue": f"↑ Late positioning ({late_d} deaths 25m+)",
            })

    # Rank levers by estimated rating impact descending and keep top 3
    levers.sort(key=lambda x: x["est_rating_gain"], reverse=True)
    top_levers = levers[:3]

    if top_levers and (final_score < 84.0 or top_levers[0]["severity"] == "high"):
        short_tip = top_levers[0]["short_cue"]
    else:
        short_tip = f"✓ Clean game — {highlight}"

    return {
        "death_penalty": round(death_penalty, 1),
        "throw_penalty": round(throw_penalty, 1),
        "impact_bonus": round(impact_bonus, 1),
        "deaths_per_10m": round(deaths_per_10m, 2),
        "outcome_adj": outcome_adj,
        "pillar_impacts": pillar_impacts,
        "levers": top_levers,
        "short_tip": short_tip,
        "has_timeline": bool(tl),
    }


def build_player_coaching_report(
    player_name: str,
    matches: List[dict],
    primary_role: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Builds a multi-game deterministic coaching report for a specific squad player:
    - Top 3 recurring focus areas (frequency & average rating gain)
    - Win vs. Loss metric splits (what drops most in losses)
    - Timeline laning & death-timing profile (when available)
    - Role fit (on-role vs off-role) & Champion fit (best vs weakest pick)
    """
    target_lower = (player_name or "").strip().lower()
    appearances: List[Tuple[dict, str, dict, dict]] = []

    for match in matches:
        if not isinstance(match, dict):
            continue
        if match.get("is_remake") or str(match.get("result", "")).upper() == "REMAKE":
            continue
        dur = match.get("duration_min")
        if isinstance(dur, (int, float)) and 0 < dur < 5.0:
            continue

        for role, pdata in (match.get("lineup") or {}).items():
            if not isinstance(pdata, dict):
                continue
            if "is_squad" in pdata and not pdata.get("is_squad"):
                continue
            if (pdata.get("player") or "").strip().lower() != target_lower:
                continue
            eval_res = score_player_in_match(role, pdata, match)
            appearances.append((match, role, pdata, eval_res))
            break

    total_games = len(appearances)
    if total_games == 0:
        return {
            "player": player_name,
            "games_analyzed": 0,
            "wins": 0,
            "losses": 0,
            "top_focus_areas": [],
            "win_vs_loss": None,
            "death_profile": None,
            "role_fit": None,
            "champion_fit": None,
        }

    wins_list = [a for a in appearances if a[0].get("result") == "WIN"]
    losses_list = [a for a in appearances if a[0].get("result") != "WIN"]

    # 1. Aggregate recurring coaching levers
    lever_agg: Dict[str, Dict[str, Any]] = {}
    for _m, _role, _pdata, ev in appearances:
        for lv in ev["coaching"]["levers"]:
            k = lv["key"]
            if k not in lever_agg:
                lever_agg[k] = {
                    "key": k,
                    "category": lv["category"],
                    "title": lv["title"],
                    "occurrences": 0,
                    "gain_sum": 0.0,
                    "latest_detail": lv["detail"],
                    "short_cue": lv["short_cue"],
                }
            lever_agg[k]["occurrences"] += 1
            lever_agg[k]["gain_sum"] += float(lv["est_rating_gain"])

    focus_areas = []
    for item in lever_agg.values():
        occ = item["occurrences"]
        avg_gain = round(item["gain_sum"] / occ, 1)
        freq_pct = round((occ / total_games) * 100.0, 1)
        priority_score = round(occ * avg_gain, 2)
        focus_areas.append({
            "key": item["key"],
            "category": item["category"],
            "title": item["title"],
            "occurrences": occ,
            "games_analyzed": total_games,
            "frequency_pct": freq_pct,
            "avg_est_gain": avg_gain,
            "priority_score": priority_score,
            "summary": f"Flagged in {occ}/{total_games} games ({freq_pct:.0f}%), avg +{avg_gain} rating upside. {item['latest_detail']}",
        })
    focus_areas.sort(key=lambda x: (x["priority_score"], x["occurrences"]), reverse=True)

    # 2. Win vs. Loss metric splits
    def _avg_metrics(subset: List[Tuple[dict, str, dict, dict]]) -> Optional[Dict[str, Any]]:
        if not subset:
            return None
        ratings, d10_list, cspm_list, vspm_list, kp_list, dpm_list, gd15_list, csd15_list = [], [], [], [], [], [], [], []
        for m, r, p, ev in subset:
            dur = max(10.0, float(m.get("duration_min") or 30.0))
            ratings.append(float(ev["rating"]))
            d10_list.append(float(ev["coaching"]["deaths_per_10m"]))
            if r != "Support" and int(p.get("cs", 0)) > 0:
                cspm_list.append(int(p.get("cs", 0)) / dur)
            if int(p.get("vision", 0)) > 0:
                vspm_list.append(int(p.get("vision", 0)) / dur)
            if p.get("kill_participation") is not None:
                kp_list.append(float(p["kill_participation"]) * 100.0)
            if int(p.get("damage", 0)) > 0:
                dpm_list.append(int(p.get("damage", 0)) / dur)
            tl = p.get("timeline") if isinstance(p.get("timeline"), dict) else None
            if tl:
                if isinstance(tl.get("gold_diff_15"), (int, float)):
                    gd15_list.append(float(tl["gold_diff_15"]))
                if isinstance(tl.get("cs_diff_15"), (int, float)):
                    csd15_list.append(float(tl["cs_diff_15"]))
        return {
            "games": len(subset),
            "avg_rating": round(sum(ratings) / len(ratings), 1),
            "deaths_per_10m": round(sum(d10_list) / len(d10_list), 2),
            "cspm": round(sum(cspm_list) / len(cspm_list), 1) if cspm_list else None,
            "vspm": round(sum(vspm_list) / len(vspm_list), 2) if vspm_list else None,
            "kp_pct": round(sum(kp_list) / len(kp_list), 1) if kp_list else None,
            "dpm": round(sum(dpm_list) / len(dpm_list), 0) if dpm_list else None,
            "gold_diff_15": round(sum(gd15_list) / len(gd15_list), 0) if gd15_list else None,
            "cs_diff_15": round(sum(csd15_list) / len(csd15_list), 1) if csd15_list else None,
        }

    win_stats = _avg_metrics(wins_list)
    loss_stats = _avg_metrics(losses_list)
    biggest_loss_drop = None
    if win_stats and loss_stats:
        drops = []
        d_diff = loss_stats["deaths_per_10m"] - win_stats["deaths_per_10m"]
        if d_diff >= 0.4:
            drops.append((d_diff * 12.0, f"Deaths jump from {win_stats['deaths_per_10m']:.1f} to {loss_stats['deaths_per_10m']:.1f}/10m in losses"))
        if win_stats["cspm"] is not None and loss_stats["cspm"] is not None:
            cs_drop = win_stats["cspm"] - loss_stats["cspm"]
            if cs_drop >= 0.6:
                drops.append((cs_drop * 8.0, f"CS/m drops from {win_stats['cspm']:.1f} (W) to {loss_stats['cspm']:.1f} (L)"))
        if win_stats["vspm"] is not None and loss_stats["vspm"] is not None:
            vis_drop = win_stats["vspm"] - loss_stats["vspm"]
            if vis_drop >= 0.15:
                drops.append((vis_drop * 25.0, f"Vision/m falls from {win_stats['vspm']:.2f} (W) to {loss_stats['vspm']:.2f} (L)"))
        if win_stats["kp_pct"] is not None and loss_stats["kp_pct"] is not None:
            kp_drop = win_stats["kp_pct"] - loss_stats["kp_pct"]
            if kp_drop >= 8.0:
                drops.append((kp_drop * 0.5, f"KP drops from {win_stats['kp_pct']:.0f}% (W) to {loss_stats['kp_pct']:.0f}% (L)"))
        if drops:
            drops.sort(key=lambda x: x[0], reverse=True)
            biggest_loss_drop = drops[0][1]

    win_vs_loss = {
        "wins": win_stats,
        "losses": loss_stats,
        "biggest_loss_drop": biggest_loss_drop,
    }

    # 3. Timeline laning & death-timing profile
    tl_games = 0
    early_d, mid_d, late_d, pre_obj_d = 0, 0, 0, 0
    pre_bldg_d_vals, trade_d_vals, obj_conv_td_vals, early_roam_td_vals = [], [], [], []
    gd10_vals, csd10_vals, gd15_vals, csd15_vals = [], [], [], []
    for _m, _r, p, _ev in appearances:
        tl = p.get("timeline") if isinstance(p.get("timeline"), dict) else None
        if not tl:
            continue
        tl_games += 1
        early_d += int(tl.get("early_deaths", 0))
        mid_d += int(tl.get("mid_deaths", 0))
        late_d += int(tl.get("late_deaths", 0))
        pre_obj_d += int(tl.get("pre_objective_deaths", 0))
        if isinstance(tl.get("pre_building_deaths"), (int, float)) and not isinstance(tl.get("pre_building_deaths"), bool):
            pre_bldg_d_vals.append(float(tl["pre_building_deaths"]))
        if isinstance(tl.get("trade_deaths"), (int, float)) and not isinstance(tl.get("trade_deaths"), bool):
            trade_d_vals.append(float(tl["trade_deaths"]))
        if isinstance(tl.get("objective_converting_takedowns"), (int, float)) and not isinstance(tl.get("objective_converting_takedowns"), bool):
            obj_conv_td_vals.append(float(tl["objective_converting_takedowns"]))
        if isinstance(tl.get("early_roam_takedowns"), (int, float)) and not isinstance(tl.get("early_roam_takedowns"), bool):
            early_roam_td_vals.append(float(tl["early_roam_takedowns"]))
        if isinstance(tl.get("gold_diff_10"), (int, float)):
            gd10_vals.append(float(tl["gold_diff_10"]))
        if isinstance(tl.get("cs_diff_10"), (int, float)):
            csd10_vals.append(float(tl["cs_diff_10"]))
        if isinstance(tl.get("gold_diff_15"), (int, float)):
            gd15_vals.append(float(tl["gold_diff_15"]))
        if isinstance(tl.get("cs_diff_15"), (int, float)):
            csd15_vals.append(float(tl["cs_diff_15"]))

    death_profile = None
    if tl_games > 0:
        death_profile = {
            "games_with_timeline": tl_games,
            "early_deaths_avg": round(early_d / tl_games, 2),
            "mid_deaths_avg": round(mid_d / tl_games, 2),
            "late_deaths_avg": round(late_d / tl_games, 2),
            "pre_objective_deaths_avg": round(pre_obj_d / tl_games, 2),
            "pre_building_deaths_avg": round(sum(pre_bldg_d_vals) / len(pre_bldg_d_vals), 2) if pre_bldg_d_vals else None,
            "trade_deaths_avg": round(sum(trade_d_vals) / len(trade_d_vals), 2) if trade_d_vals else None,
            "objective_converting_takedowns_avg": round(sum(obj_conv_td_vals) / len(obj_conv_td_vals), 2) if obj_conv_td_vals else None,
            "early_roam_takedowns_avg": round(sum(early_roam_td_vals) / len(early_roam_td_vals), 2) if early_roam_td_vals else None,
            "avg_gold_diff_10": round(sum(gd10_vals) / len(gd10_vals), 0) if gd10_vals else None,
            "avg_cs_diff_10": round(sum(csd10_vals) / len(csd10_vals), 1) if csd10_vals else None,
            "avg_gold_diff_15": round(sum(gd15_vals) / len(gd15_vals), 0) if gd15_vals else None,
            "avg_cs_diff_15": round(sum(csd15_vals) / len(csd15_vals), 1) if csd15_vals else None,
        }

    # 4. Role Fit (on-role vs off-role)
    role_counts: Dict[str, int] = {}
    for _m, r, _p, _ev in appearances:
        role_counts[r] = role_counts.get(r, 0) + 1
    inferred_primary = primary_role if primary_role in ("Top", "Jungle", "Mid", "Bot", "Support") else max(role_counts, key=role_counts.get)
    on_role_ratings = [ev["rating"] for _m, r, _p, ev in appearances if r == inferred_primary]
    off_role_ratings = [ev["rating"] for _m, r, _p, ev in appearances if r != inferred_primary]
    role_fit = {
        "primary_role": inferred_primary,
        "on_role_games": len(on_role_ratings),
        "off_role_games": len(off_role_ratings),
        "on_role_avg": round(sum(on_role_ratings) / len(on_role_ratings), 1) if on_role_ratings else None,
        "off_role_avg": round(sum(off_role_ratings) / len(off_role_ratings), 1) if off_role_ratings else None,
        "delta": (
            round((sum(on_role_ratings) / len(on_role_ratings)) - (sum(off_role_ratings) / len(off_role_ratings)), 1)
            if on_role_ratings and off_role_ratings
            else None
        ),
    }

    # 5. Champion Fit
    champ_agg: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for m, r, p, ev in appearances:
        ck = (p.get("champion", "Unknown"), r)
        if ck not in champ_agg:
            champ_agg[ck] = {"champion": ck[0], "role": r, "games": 0, "wins": 0, "rating_sum": 0.0}
        champ_agg[ck]["games"] += 1
        if m.get("result") == "WIN":
            champ_agg[ck]["wins"] += 1
        champ_agg[ck]["rating_sum"] += float(ev["rating"])

    champ_entries = [
        {
            "champion": c["champion"],
            "role": c["role"],
            "games": c["games"],
            "win_rate": round((c["wins"] / c["games"]) * 100.0, 1),
            "avg_rating": round(c["rating_sum"] / c["games"], 1),
        }
        for c in champ_agg.values()
    ]
    qualified = [c for c in champ_entries if c["games"] >= 2] or champ_entries
    qualified.sort(key=lambda x: (x["avg_rating"], x["win_rate"], x["games"]), reverse=True)
    champion_fit = {
        "best_pick": qualified[0] if qualified else None,
        "weakest_pick": qualified[-1] if len(qualified) > 1 else None,
    }

    return {
        "player": player_name,
        "games_analyzed": total_games,
        "wins": len(wins_list),
        "losses": len(losses_list),
        "top_focus_areas": focus_areas[:3],
        "win_vs_loss": win_vs_loss,
        "death_profile": death_profile,
        "role_fit": role_fit,
        "champion_fit": champion_fit,
    }


def build_squad_coaching_summary(matches: List[dict]) -> Dict[str, Any]:
    """
    Aggregates squad-wide recurring rating drains across all proper matches for the
    Overview tab's 'Coaching & Leaks' summary section.
    """
    proper_matches = [
        m for m in matches
        if isinstance(m, dict)
        and not m.get("is_remake")
        and str(m.get("result", "")).upper() != "REMAKE"
        and not (isinstance(m.get("duration_min"), (int, float)) and 0 < m.get("duration_min") < 5.0)
    ]
    if not proper_matches:
        return {
            "games_analyzed": 0,
            "squad_appearances": 0,
            "avg_death_penalty": 0.0,
            "top_leaks": [],
        }

    lever_agg: Dict[str, Dict[str, Any]] = {}
    total_appearances = 0
    total_death_penalty = 0.0

    for match in proper_matches:
        for role, pdata in (match.get("lineup") or {}).items():
            if not isinstance(pdata, dict):
                continue
            if "is_squad" in pdata and not pdata.get("is_squad"):
                continue
            ev = score_player_in_match(role, pdata, match)
            total_appearances += 1
            total_death_penalty += float(ev["coaching"]["death_penalty"])
            pname = pdata.get("player", "Unknown")

            for lv in ev["coaching"]["levers"]:
                k = lv["key"]
                if k not in lever_agg:
                    lever_agg[k] = {
                        "key": k,
                        "category": lv["category"],
                        "title": lv["title"],
                        "occurrences": 0,
                        "gain_sum": 0.0,
                        "players": {},
                    }
                lever_agg[k]["occurrences"] += 1
                lever_agg[k]["gain_sum"] += float(lv["est_rating_gain"])
                lever_agg[k]["players"][pname] = lever_agg[k]["players"].get(pname, 0) + 1

    leaks = []
    for item in lever_agg.values():
        occ = item["occurrences"]
        avg_gain = round(item["gain_sum"] / occ, 1)
        rate_pct = round((occ / max(1, total_appearances)) * 100.0, 1)
        top_players = sorted(item["players"].items(), key=lambda x: x[1], reverse=True)[:3]
        leaks.append({
            "key": item["key"],
            "category": item["category"],
            "title": item["title"],
            "occurrences": occ,
            "rate_pct": rate_pct,
            "avg_est_gain": avg_gain,
            "total_points_impact": round(item["gain_sum"], 1),
            "top_affected_players": [p for p, _cnt in top_players],
            "summary": f"Appears in {occ} squad game-slots ({rate_pct:.0f}%), costing ~{avg_gain} rating pts when triggered.",
        })
    leaks.sort(key=lambda x: (x["total_points_impact"], x["occurrences"]), reverse=True)

    return {
        "games_analyzed": len(proper_matches),
        "squad_appearances": total_appearances,
        "avg_death_penalty": round(total_death_penalty / max(1, total_appearances), 2),
        "top_leaks": leaks[:4],
    }

