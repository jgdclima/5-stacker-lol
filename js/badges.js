/**
 * Highlight badge catalog & aggregation helpers shared across the Badges tab,
 * Player Cards, and Player Detail Modal.
 */

import { isSquadLineupEntry } from './utils.js';

export const DEFAULT_BADGE_CATALOG = [
  // Positive Standout Badges (13)
  { name: 'Objective Thief', category: 'positive', icon: '🎯', description: 'Stole Baron, Dragon, or another epic monster.' },
  { name: 'Untouchable', category: 'positive', icon: '👻', description: '0 deaths with 5+ takedowns (rating 55+).' },
  { name: 'Clutch Guardian', category: 'positive', icon: '🫶', description: 'Saved allies from death 2+ times (rating 55+).' },
  { name: 'Ace in Defeat', category: 'positive', icon: '💎', description: 'Earned a 78+ rating in a loss.' },
  { name: 'Lane Bully', category: 'positive', icon: '🥊', description: '3+ solo kills or dominant CS/gold laning lead.' },
  { name: 'Playmaker', category: 'positive', icon: '⚡', description: '10+ pick/CC kills, or high CC/min with 55%+ KP.' },
  { name: 'Siege Master', category: 'positive', icon: '🏰', description: '10k+ turret dmg, or top turret dmg (5k+) & 3+ turrets.' },
  { name: 'Objective Commander', category: 'positive', icon: '🐉', description: '3+ epic monsters with 15k+ obj dmg (or Jungle).' },
  { name: 'Hypercarry DPS', category: 'positive', icon: '🔥', description: 'Damage pillar ≥ 82 and 3.5+ KDA on a damage subclass.' },
  { name: 'Unkillable Frontline', category: 'positive', icon: '🛡️', description: 'Frontline pillar ≥ 82 with ≤ 2.2 deaths/10m.' },
  { name: 'Peel & Enchanter Carry', category: 'positive', icon: '✨', description: '6k+ heal/shield (or 220+/min on Support/Enchanter/Warden).' },
  { name: 'Vision Oracle', category: 'positive', icon: '👁️', description: 'Support with vision pillar ≥ 82 and 2.2+ vision/min.' },
  { name: 'Map Omnipresence', category: 'positive', icon: '🌐', description: '70%+ kill participation with 2.5+ KDA.' },
  // Banter / Struggle Badges (8)
  { name: 'Backpack', category: 'struggle', icon: '🎒', description: 'Won the game with a rating below 55.' },
  { name: 'Carry Abandoner', category: 'struggle', icon: '🏃', description: 'Roaming Support in a loss while Bot struggled (< 55).' },
  { name: 'Free Ward Hoarder', category: 'struggle', icon: '📦', description: 'Support with under 1.35 vision score/min.' },
  { name: 'Limit Tester', category: 'struggle', icon: '🎲', description: 'Rating < 55 with 2.8+ deaths/10m and 18%+ dmg share.' },
  { name: 'Damage Sponge', category: 'struggle', icon: '🧽', description: 'Rating < 55 with 2.5+ deaths/10m and high dmg taken.' },
  { name: 'Grey Screen Tourist', category: 'struggle', icon: '💀', description: 'Rating < 55 with 2.8+ deaths/10m.' },
  { name: 'AFK Farming', category: 'struggle', icon: '🌾', description: 'Rating < 55 with < 35% KP and 5.5+ CS/min (non-Support).' },
  { name: 'Pacifist', category: 'struggle', icon: '🕊️', description: 'Rating < 55 on a damage subclass with < 13% dmg share.' },
  // Neutral Fallback Badges (2)
  { name: 'Solid Contributor', category: 'neutral', icon: '✅', description: 'Rating 65+ without a standout feat.' },
  { name: 'One Teammate of All Time', category: 'neutral', icon: '😐', description: 'Rating 55–64 without a standout or struggle badge.' }
];

export const BADGE_CATEGORY_META = {
  positive: { label: 'Positive Standout', shortLabel: 'Positive', icon: '✨' },
  struggle: { label: 'Banter & Struggle', shortLabel: 'Banter / Struggle', icon: '💀' },
  neutral: { label: 'Neutral Fallbacks', shortLabel: 'Neutral', icon: '😐' }
};

export function resolveBadgeCatalog(rawCatalog) {
  const list = Array.isArray(rawCatalog) && rawCatalog.length > 0
    ? rawCatalog
    : DEFAULT_BADGE_CATALOG;
  const byName = new Map();
  list.forEach(entry => {
    if (entry && entry.name) {
      byName.set(entry.name, entry);
    }
  });
  return { list, byName };
}

export function getBadgeMeta(badgeName, byName) {
  if (!badgeName) return null;
  if (byName && byName.has(badgeName)) {
    return byName.get(badgeName);
  }
  return {
    name: badgeName,
    category: 'neutral',
    icon: '🏅',
    description: 'Legacy match highlight badge.'
  };
}

/**
 * Computes per-badge leaderboards and per-player badge breakdowns from `matches`.
 *
 * Options:
 * - `filters`: { role, player, mode, minGames, search }
 * - `squadNames`: lowercase Set of verified squad member names
 * - `badgeCatalog`: optional raw catalog array from `rating_formulas.badge_catalog`
 * - `sortBy`: 'count' | 'rate'
 */
export function computeBadgeStats(matches, filters = {}, squadNames = null, badgeCatalog = null, sortBy = 'count') {
  const { list, byName } = resolveBadgeCatalog(badgeCatalog);
  const roleFilter = filters.role || 'ALL';
  const playerFilter = filters.player || 'ALL';
  const searchFilter = (filters.search || '').trim().toLowerCase();
  const minGamesGlobal = Number(filters.minGames) || 1;
  const rateMinGames = Math.max(3, minGamesGlobal);

  const badgeMap = new Map();
  list.forEach(meta => {
    badgeMap.set(meta.name, {
      ...meta,
      totalAwarded: 0,
      countsByPlayer: new Map()
    });
  });

  const playerGames = new Map();
  const playerBadges = new Map();
  let totalAwards = 0;

  (matches || []).forEach(match => {
    const lineup = match.lineup || {};
    Object.entries(lineup).forEach(([role, pdata]) => {
      if (!isSquadLineupEntry(pdata, squadNames)) return;
      if (roleFilter !== 'ALL' && role !== roleFilter) return;
      const pname = pdata.player;
      if (playerFilter !== 'ALL' && pname !== playerFilter) return;

      const highlight = (pdata.highlight || '').trim();
      if (searchFilter) {
        const hay = `${pname} ${pdata.champion || ''} ${role} ${highlight}`.toLowerCase();
        const matchMeta = `${match.match_id || ''} ${match.mode || ''} ${match.mvp || ''}`.toLowerCase();
        if (!hay.includes(searchFilter) && !matchMeta.includes(searchFilter)) return;
      }

      playerGames.set(pname, (playerGames.get(pname) || 0) + 1);
      if (!highlight) return;

      if (!badgeMap.has(highlight)) {
        const inferred = getBadgeMeta(highlight, byName);
        badgeMap.set(highlight, {
          ...inferred,
          totalAwarded: 0,
          countsByPlayer: new Map()
        });
      }

      const bEntry = badgeMap.get(highlight);
      bEntry.totalAwarded += 1;
      bEntry.countsByPlayer.set(pname, (bEntry.countsByPlayer.get(pname) || 0) + 1);
      totalAwards += 1;

      if (!playerBadges.has(pname)) playerBadges.set(pname, new Map());
      const pb = playerBadges.get(pname);
      pb.set(highlight, (pb.get(highlight) || 0) + 1);
    });
  });

  // Build per-badge leaderboard cards
  const badges = [];
  badgeMap.forEach(entry => {
    const rawEarners = [];
    entry.countsByPlayer.forEach((count, player) => {
      const games = playerGames.get(player) || count;
      const rate = +((count / Math.max(1, games)) * 100).toFixed(1);
      rawEarners.push({ player, count, games, rate });
    });

    let eligible = rawEarners;
    if (sortBy === 'rate') {
      eligible = rawEarners.filter(e => e.games >= rateMinGames);
      eligible.sort((a, b) => (b.rate - a.rate) || (b.count - a.count) || a.player.localeCompare(b.player));
    } else {
      eligible.sort((a, b) => (b.count - a.count) || (b.rate - a.rate) || a.player.localeCompare(b.player));
    }

    const topValue = eligible.length > 0
      ? (sortBy === 'rate' ? eligible[0].rate : eligible[0].count)
      : null;

    const leaders = [];
    const runnersUp = [];
    eligible.forEach(e => {
      const val = sortBy === 'rate' ? e.rate : e.count;
      if (topValue !== null && val === topValue) {
        leaders.push({ ...e, isLeader: true });
      } else if (runnersUp.length < 3) {
        runnersUp.push({ ...e, isLeader: false });
      }
    });

    badges.push({
      name: entry.name,
      category: entry.category,
      icon: entry.icon,
      description: entry.description,
      totalAwarded: entry.totalAwarded,
      leaders,
      runnersUp,
      eligibleCount: eligible.length,
      rawEarnerCount: rawEarners.length
    });
  });

  // Build per-player summaries (top positive, top struggle, full grouped breakdown)
  const players = new Map();
  playerGames.forEach((games, player) => {
    const pb = playerBadges.get(player) || new Map();
    const byCategory = { positive: [], struggle: [], neutral: [] };

    pb.forEach((count, name) => {
      const meta = getBadgeMeta(name, byName);
      const cat = byCategory[meta.category] ? meta.category : 'neutral';
      const rate = +((count / Math.max(1, games)) * 100).toFixed(1);
      byCategory[cat].push({
        name: meta.name,
        category: cat,
        icon: meta.icon,
        description: meta.description,
        count,
        games,
        rate
      });
    });

    const sortItems = arr => arr.sort((a, b) => (b.count - a.count) || (b.rate - a.rate) || a.name.localeCompare(b.name));
    sortItems(byCategory.positive);
    sortItems(byCategory.struggle);
    sortItems(byCategory.neutral);

    players.set(player, {
      player,
      games,
      topPositive: byCategory.positive[0] || null,
      topStruggle: byCategory.struggle[0] || null,
      byCategory,
      totalPositive: byCategory.positive.reduce((s, x) => s + x.count, 0),
      totalStruggle: byCategory.struggle.reduce((s, x) => s + x.count, 0),
      totalNeutral: byCategory.neutral.reduce((s, x) => s + x.count, 0)
    });
  });

  const mostPositive = badges
    .filter(b => b.category === 'positive' && b.totalAwarded > 0)
    .sort((a, b) => b.totalAwarded - a.totalAwarded)[0] || null;
  const mostStruggle = badges
    .filter(b => b.category === 'struggle' && b.totalAwarded > 0)
    .sort((a, b) => b.totalAwarded - a.totalAwarded)[0] || null;

  return {
    badges,
    players,
    totalAwards,
    uniqueBadgesEarned: badges.filter(b => b.totalAwarded > 0).length,
    totalCatalogCount: badges.length,
    mostPositive,
    mostStruggle,
    rateMinGames,
    sortBy
  };
}
