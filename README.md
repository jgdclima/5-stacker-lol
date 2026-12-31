# 🎮 League of Legends 5-Stack Coordinator Discord Bot

Playing League of Legends as an organized five-player team is an entirely different game compared to Solo/Duo queue. The vast majority of players would agree that the most fun to way to play League of Legends is with friends as opposed to strangers. However, it can be challenging to coordinate sessions where 5 friends are available at the same time, or how to manage role preferences or what to do when more than 5 friends are available to play. Additionally, there are limited tools available to allow for a team to analyze their own games without including data from "randos".

This is where 5 Stacker Lol comes in. The app has 2 main interfaces. One is the discord bot that helps to coordinate joint game sessions and display match data in Discord. The other is a web dashboard that displays the players stats and deeper analytics and trends over time. 

---

## 🚀 Quick Start for Your Group

Want to run your own independent instance for your friends? Every channel name, role name, timezone, schedule window, button label, and inside joke is customizable via the built-in **Setup Wizard**.

### Option 1: Local Python (Easiest)
```bash
git clone <your-repo-url>
cd 5-stacker-lol
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 setup_wizard.py
```
`setup_wizard.py` opens a local web form at `http://127.0.0.1:8765` that guides you through:
1. **Squad & Branding** (name, crest, timezone)
2. **Discord Setup** (Bot Token test, interactive Bot Invite URL generator, channel & role names, optional Guild ID for instant slash-command sync)
3. **Schedule & Region** (Riot routing region + optional Ranked 5s window toggle)
4. **Optional Integrations & Web Portal**:
   - **Built-in Web Server (Zero GitHub Needed)** — toggle on to serve the web dashboard directly from the bot at `http://localhost:8080`.
   - **GitHub Pages (Free Public URL)** — 4-step click-by-click guide inside the wizard to auto-publish sanitized stats to `gh-pages`.
   - **Riot API** (auto match tracking & coaching) and **GitHub Feedback** (`/feedback` tickets) — both cleanly auto-disable if skipped.
5. **Flavor & Labels** (bench label, squad emoji, RSVP button labels, banners, and synergy thread titles)
6. **Review, Save & Launch** (writes `.env` + `config.json` and launches the bot via `relaunch.py`)

Re-run `python3 setup_wizard.py` anytime to edit settings — saved secrets in `.env` are kept intact unless replaced.

### Option 2: Docker
1. Run `python3 setup_wizard.py` (or copy `.env.example` → `.env` and `config.example.json` → `config.json`).
2. Start the container:
   ```bash
   docker compose up -d --build
   ```
3. Optional NAS guide: see [DEPLOYMENT_SYNOLOGY.md](DEPLOYMENT_SYNOLOGY.md) for Synology Container Manager setup.

### Option 3: 1-Click Google Cloud Deploy ($0/month Always Free)

[![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/jgdclima/5-stacker-lol&cloudshell_tutorial=deploy/gcp/tutorial.md)

Deploy 24/7 on Google Cloud's **Always Free** `e2-micro` tier (`us-central1`, `us-west1`, or `us-east1`, 30 GB persistent disk) with secrets stored in **GCP Secret Manager**:
1. Click **Open in Cloud Shell** above to clone the repo and open the guided walkthrough ([deploy/gcp/tutorial.md](deploy/gcp/tutorial.md)).
2. Run `./deploy/gcp/deploy.sh` — it prompts for your Discord Bot Token (and optional Riot/GitHub tokens), creates a least-privilege service account, provisions the `e2-micro` VM with Docker Compose, and keeps `data/league_stats.json` on persistent disk.
3. Pull future updates anytime (without losing match history) via `./deploy/gcp/update.sh`.

### Privacy & Optional Anonymous Telemetry
- Usage telemetry is **strictly opt-in (`telemetry.enabled: false` by default)**.
- Local aggregate counts are saved to `data/usage_stats.json` (gitignored). When you explicitly opt in and set a collector URL in `setup_wizard.py`, the bot sends periodic anonymous heartbeats (command counts, error class names, feature flags, coarse roster size bucket, session/match totals — zero Discord IDs, names, Riot IDs, or IPs).
- To deploy your own free Cloudflare Worker + D1 collector (for project analytics and live portfolio/case-study stats), see [telemetry-worker/README.md](telemetry-worker/README.md).

---

## 🔒 Server Configuration & Strict Channel Lock

1. **Text Channel Lockdown (Configurable via `config.json` / `COORDINATION_CHANNEL`)**:
   - All session coordination, polls, alerts, and commands are strictly locked to your configured text channel (default: **`#5-stackers`**).
   - The bot **will not interact with, reply to, or message any other text channel** in your Discord server.
   - Any commands attempted outside that channel are rejected with an ephemeral notice.

2. **Roster Definition by Role (Configurable via `config.json` / `ROSTER_ROLE`)**:
   - The squad roster is defined by your configured Discord role (default: **`@LoL Squad`**).
   - Only members with that role can propose sessions, RSVP to the starting 5 or substitute bench, and appear on the official `/roster`.
   - When a 5-player quorum is reached, the bot alerts the starting 5 and mentions your roster role inside your coordination channel.

---

## 🌟 Key Features

* **Flexible 5-Player Quorum & Automatic Bench Promotion**:
  - Any 5 players out of your group can form a starting squad.
  - When the 5th player RSVPs with **✅ Join 5-Stack**, the bot instantly fires a **Lobby Ready** alert notifying the starting five.
  - Subsequent signups (6th to 10th) are placed onto the **Substitutes / Bench**.
  - **Auto-Promotion**: If a starting 5 player clicks **❌ Can't Make It**, the first bench substitute is automatically promoted to the starting roster without manual re-coordination.

* **Natural Language Scheduling & Weekend Ranked 5s Detection**:
  - Schedule sessions naturally using phrases like `"Tonight 8:30pm"`, `"Friday 9pm"`, or `"Tomorrow 7pm"`.
  - Automatically evaluates whether the *intended session time* falls inside Riot's weekend **Ranked 5s** tournament draft queue windows (Friday, Saturday, Sunday 8:00 PM – 1:00 AM local time).
  - Automatically falls back to **Ranked Flex (5-stack)** for weekday sessions.

* **15-Minute Countdown Reminders**:
  - Automatically alerts the 5 confirmed starters in `#5-stackers` exactly 15 minutes before game time so the squad can queue up on time.

* **Session Rescheduling & Participant Alerts (`/edit-session`)**:
  - Session creators or admins can reschedule any planned session. The bot re-evaluates queue modes, updates the session card, and pings everyone currently signed up with an availability alert.

* **Multi-Pair Chemistry & Synergy Engine (`/synergy`)**:
  - Tracks pairwise chemistry across key map partnerships in 4 auto-updating Living Threads:
    - **Botlane** (Bot + Support)
    - **Mid + Jungle** (2v2 Core Playmakers)
    - **Top + Jungle** (Topside Gank / Dive Synergy)
    - **Support + Jungle** (Roam & Vision / Objective Control)
  - Powered by a holistic role- and champion-aware rating engine with Bayesian confidence dampening and a 3-game minimum leaderboard threshold.

* **Interactive Multi-Select Discord UI**:
  - Persistent buttons that survive bot reboots without failing.
  - Native **Multi-Select Role Dropdown**: Players can select 1 to 5 role preferences (e.g. `Mid` + `Bot`).

* **Interactive Modular Hextech Web Dashboard (`web/`)**:
  - Modular Vanilla ES frontend (`web/index.html`, `web/css/styles.css`, `web/js/*.js`) paired with decoupled, privacy-sanitized JSON payloads (`web/data/live_payload.json`, `web/data/demo_payload.json`) and a zero-CORS `file://` fallback bundle (`web/data/dashboard_bundle.js`).
  - Automatically exports local payloads on bot startup and whenever stats save (`StatsManager.save()`). Can be served locally via the built-in web server toggle (`dashboard.local_server_enabled` in `config.json`), previewed via `python export_dashboard.py --serve`, or optionally synced to GitHub Pages (`gh-pages` branch).
  - Features a **5-Stack Lineup & Role Optimizer (`🧠 Squad Builder`)** evaluating all `5! = 120` lane permutations, interactive **6-Pillar Radar Charts** with head-to-head player comparisons, **Automated Executive Insights**, and **Live Data** default with one-click **Demo Preview** fallback when no live matches exist yet.

---

## 📊 Holistic Rating & Synergy System Overview

All post-game player ratings, Match MVP selections, and pairwise synergy scores are computed by [`rating_engine.py`](rating_engine.py) using rich telemetry from Riot's **Match-v5 API** (including participant stats and `challenges` sub-metrics).

### 1. Individual Player Rating (`0–100`) & Match MVP Selection

Instead of judging every player strictly by KDA or raw damage, each participant is evaluated across **6 Performance Pillars**:

| Pillar | Key Riot Match-v5 & `challenges` Metrics |
| :--- | :--- |
| **1. Combat & KDA Efficiency** | KDA ratio, Kill Participation (`killParticipation`) benchmarked by role, deaths per 5 min survival rate, `soloKills`, `outnumberedKills`, and carry kill-share conversion. |
| **2. Damage & Carry Output** | Damage to champions per minute (DPM) benchmarked against champion kit archetype, plus team damage share (`teamDamagePercentage`). |
| **3. Objective & Structural Pressure** | Turret damage, `turretTakedowns`, `turretPlatesTaken`, objective damage, `dragonTakedowns`, `baronTakedowns`, `riftHeraldTakedowns`, `voidMonsterKill` (Void Grubs), and `epicMonsterSteals`. |
| **4. Frontline & Durability** | Self-mitigated damage per minute (`damageSelfMitigated`), team damage taken share (`damageTakenOnTeamPercentage`), and tanking efficiency `(damage_taken + mitigated) / deaths`. |
| **5. Utility, CC & Team Enablement** | Crowd control score per minute (`timeCCingOthers`), effective ally healing & shielding (`effectiveHealAndShielding`), `saveAllyFromDeath`, `immobilizeAndKillWithAlly`, and `pickKillWithAlly`. |
| **6. Vision, Economy & Lane Dominance** | Role-normalized CS/min and Vision Score/min (`visionScore`), plus laning leads (`laningPhaseGoldExpAdvantage`, `maxCsAdvantageOnLaneOpponent`, `controlWardsPlaced`, `wardTakedowns`). |

#### Blended Role (55%) + Official LoL Wiki Champion Subclass (45%) Weighting
A player's pillar weights are dynamically blended from **55% Assigned Role** (`Top`, `Jungle`, `Mid`, `Bot`, `Support`) and **45% Official LoL Wiki Champion Subclass** (7 parent classes → 13 subclasses, with **60/40 primary/secondary blending** for the 19 official dual-subclass hybrids and kit-matched functional profiles for the 14 `Specialist` champions):

| Role / Official Subclass | Combat | Damage | Objective | Frontline | Utility | Macro / Vision |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Role: Top** | 22% | 20% | 20% | 22% | 8% | 8% |
| **Role: Jungle** | 22% | 14% | 30% | 12% | 12% | 10% |
| **Role: Mid** | 26% | 32% | 12% | 6% | 12% | 12% |
| **Role: Bot (ADC)** | 26% | 36% | 14% | 4% | 6% | 14% |
| **Role: Support** | 20% | 8% | 8% | 12% | 28% | 24% |
| *Controller: Enchanter* | 18% | 4% | 6% | 6% | 40% | 26% |
| *Controller: Catcher* | 20% | 8% | 8% | 12% | 30% | 22% |
| *Fighter: Juggernaut* | 22% | 22% | 24% | 20% | 5% | 7% |
| *Fighter: Diver* | 26% | 22% | 18% | 18% | 9% | 7% |
| *Mage: Burst* | 26% | 36% | 10% | 4% | 12% | 12% |
| *Mage: Battlemage* | 24% | 34% | 12% | 10% | 10% | 10% |
| *Mage: Artillery* | 22% | 40% | 12% | 2% | 10% | 14% |
| *Marksman* | 26% | 38% | 14% | 2% | 4% | 16% |
| *Slayer: Assassin* | 36% | 32% | 11% | 4% | 7% | 10% |
| *Slayer: Skirmisher* | 28% | 28% | 22% | 10% | 4% | 8% |
| *Tank: Vanguard* | 18% | 8% | 14% | 34% | 18% | 8% |
| *Tank: Warden* | 16% | 6% | 10% | 28% | 26% | 14% |
| *Specialist (Kit-Matched)* | 22% | 22% | 16% | 12% | 14% | 14% |

* **Why Blending Matters**: An Enchanter Support (`Soraka`/`Lulu`) who goes `1/1/24` with 14k healing and 2.5 vision/min, or a Splitpusher Top (`Yorick`/`Tryndamere`) who takes 5 turrets and 14k structural damage, can earn an `S`/`S+` rating and **Match MVP** on equal footing with a high-kill Marksman or Assassin—while off-meta flex picks (e.g., `Taliyah` Jungle or `Thresh` Top) are automatically evaluated on both their map position and their champion's kit.
* **Excess-Death Liability & Outcome Adjustment**: Exceeding `2.0` deaths per 10 minutes applies a scaling liability penalty (stricter for fragile carry archetypes), and match outcome adds `+2.5` for a Win or `-1.5` for a Loss.
* **Letter Grades & Standout Badges**:
  - **Grades**: `S+` ($\ge 88$), `S` ($\ge 80$), `A+` ($\ge 73$), `A` ($\ge 65$), `B` ($\ge 55$), `C` ($< 55$).
  - **Standout Badges**: Automatically awarded on match recaps (`Splitpush Titan`, `Objective Commander`, `Peel & Enchanter Carry`, `Unkillable Frontline`, `Vision Oracle`, `Hypercarry DPS`, `Map Omnipresence`, `Deathless Precision`).
* **Strict `@LOLers` MVP Selection**: Only verified `@LOLers` squad members (`is_squad=True`) are eligible to be named Match MVP.

---

### 2. Pairwise Chemistry & Synergy Rating (`0–100`)

The 4 synergy leaderboards (`Bot + Support`, `Mid + Jungle`, `Top + Jungle`, `Support + Jungle`) evaluate each `@LOLers` duo across 4 dimensions:

$$\text{Synergy Score} = 0.42 \times \text{Bayesian WR} + 0.24 \times \text{Dampened Duo Rating} + 0.14 \times \text{Pair Coordination} + 0.20 \times \text{Duo KDA}$$

1. **Bayesian-Dampened Win Rate (42%)**: Blends the duo's raw win rate toward a `50%` prior over a 5-game confidence ramp ($\text{confidence} = \min(1.0, \text{games}/5)$) so 1- or 2-game samples cannot artificially outrank established partnerships.
2. **Role & Champion-Adjusted Duo Rating (24%)**: The mean of both partners' holistic `0–100` individual match ratings across all games played together in those two roles (dampened toward a `62.0` baseline for $< 3$ games).
3. **Position-Pair Coordination Score (14%)**: Measures how effectively the two specific positions executed their partnership responsibilities together:
   - **Bot + Support**: Combined kill participation, ADC damage/min conversion, Support vision/min, and Support peel (`effective_heal_shield` + CC score).
   - **Mid + Jungle**: 2v2 skirmish participation, joint CC/pick kills (`immobilizeAndKillWithAlly` + `pickKillWithAlly`), and neutral objective control (Dragons, Void Grubs, Heralds, Barons).
   - **Top + Jungle**: Topside pressure (`turretTakedowns`, Rift Heralds, Void Grubs), joint CC/pick kills, and kill participation.
   - **Support + Jungle**: Combined vision control per minute (`visionScore / min`), roam pick kills, and kill participation.
4. **Combined Duo KDA Efficiency (20%)**: Normalized combined $(K + A) / \max(1, D)$ capped at `6.0` KDA $= 100$.

#### Synergy Tiers & Leaderboard Eligibility
* **Tiers**: `S Tier` ($\ge 80.0$), `A Tier` ($65.0\text{–}79.9$), `B Tier` ($< 65.0$).
* **Dynamic Chemistry Tags**: Duos earn contextual tags based on their strengths (`2v8 Bot Kingdom`, `Map Terror 2v2`, `Topside Raidbosses`, `Vision & Roam Lords`, `Lethal Core`, `Objective Anchors`, `High-Impact Duo`, or `Developing Chemistry`).
* **Strict Eligibility Rules**:
  - **Both** players in the pair must be `@LOLers` members (`is_squad=True`).
  - A pair must have played **at least 3 games together** (`MIN_SYNERGY_GAMES = 3`) in that specific role combination to appear on the chemistry leaderboards.

---

## 🌐 Interactive Modular Web Dashboard & Portfolio Case Study

The project includes a modular, zero-build Vanilla ES web application in [`web/`](web/) paired with a dedicated Product Design & Data Analytics Case Study at [`web/case-study.html`](web/case-study.html). `export_dashboard.py` compiles squad stats into decoupled, privacy-sanitized JSON payloads (`web/data/live_payload.json` and `web/data/demo_payload.json`) without overwriting authored HTML/CSS/JS source files.

### ✨ Dashboard Features

* **Portfolio Case Study (`web/case-study.html`)**: Explains the behavioral UX state machine, anti-noise Living Card + Thread architecture, 55% Role / 45% Kit Rating Engine, Empirical Bayes synergy dampening, and hybrid NAS-to-GitHub Pages deployment.
* **5-Stack Lineup & Role Optimizer (`🧠 Squad Builder`)**: Select any 5 available squad members to evaluate all `5! = 120` role assignments (`Top`, `Jungle`, `Mid`, `Bot`, `Support`), optimizing individual role proficiency + all 4 pairwise duo synergy scores.
* **Interactive 6-Pillar Radar & Head-to-Head Comparison**: Click any player card or row to inspect their 6-Pillar Radar Chart compared against the squad average or head-to-head against another squad member.
* **Automated Executive Insights**: Surfaces role bottlenecks, champion kit archetype win-rate lift, top map partnerships, and 6-pillar standout specialists dynamically.
* **Live Sessions & Quorum Tracking**: Real-time inspection of active and upcoming sessions, confirmed starters with selected roles, bench substitutes, and session activity logs.
* **4 Living Synergy Leaderboards**: Filterable chemistry leaderboards for **Botlane**, **Mid + Jungle**, **Top + Jungle**, and **Support + Jungle** with Bayesian win rates, duo KDAs, and chemistry tags.
* **Demo-First Portfolio Mode (`?mode=demo` / `?mode=live`)**: Defaults to the rich **"The Summoner's Ten"** demonstration dataset for portfolio visitors while allowing instant switching (or `?mode=live` deep-linking) to inspect live NAS-synced squad records.
* **Integrated Feedback & Ticket Builder**: Create pre-formatted GitHub issues for bug reports, feature requests, or rating balance proposals directly from the browser.

---

### 🚀 Generating, Syncing, and Serving the Dashboard

The data payloads are exported automatically whenever the bot runs or saves stats, and sanitized live match updates are automatically pushed to the `gh-pages` branch whenever new matches are logged or synced (when `GITHUB_TOKEN` is configured). You can also run these manually:

#### 1. Preview with Built-in HTTP Server
Run the exporter with `--serve` to refresh `web/data/` payloads and launch a local web server:
```bash
python export_dashboard.py --serve 8080
```
Open **`http://localhost:8080`** for the dashboard or **`http://localhost:8080/case-study.html`** for the portfolio case study.

#### 2. Manual Export & GitHub Pages Live Sync
Export `web/data/live_payload.json`, `web/data/demo_payload.json`, and `web/data/dashboard_bundle.js` (and optionally push sanitized live match data to `gh-pages`):
```bash
python export_dashboard.py --data data/league_stats.json
python export_dashboard.py --data data/league_stats.json --push-gh-pages
```

#### 3. Hosting & Privacy Architecture
* **GitHub Pages (`gh-pages` branch)**: `.github/workflows/deploy-pages.yml` automatically deploys `web/` whenever frontend/analytics code changes on `main`, while preserving the live `data/live_payload.json` pushed by the NAS bot.
* **Privacy Sanitization**: Before writing or pushing `live_payload.json`, `export_dashboard.py` strips raw Discord snowflake IDs (`id`, `creator_id`, `channel_id`, `message_id`, `thread_id`) and immutable Riot `puuid` strings while preserving player display names, Riot GameNames, match telemetry, and session history.
* **Direct File Access (`file://`)**: Double-click `web/index.html` or `web/case-study.html` locally — `web/js/data-loader.js` seamlessly falls back to `web/data/dashboard_bundle.js` when `fetch()` is restricted over `file://`.

---

## 🚀 Quick Setup & Installation

### Step 1: Create a Discord Application
1. Go to the [Discord Developer Portal](https://discord.com/developers/applications).
2. Click **New Application**, name it `League 5-Stack Coordinator`.
3. In the left sidebar, click **Bot**:
   - Click **Reset Token** and copy your bot token into `.env`.
   - Under **Privileged Gateway Intents**, enable **Server Members Intent** (and optionally **Message Content Intent**).
4. In the left sidebar, click **Installation**:
   - Under **Installation Contexts**, ensure **Guild Install** is checked (required to add the bot to servers).
   - Click **Save Changes**.
5. In the left sidebar, click **OAuth2 > URL Generator**:
   - Under **Scopes**, check `bot`.
   - Under **Bot Permissions**, check:
     - `View Channels`
     - `Send Messages`
     - `Embed Links`
     - `Read Message History`
     - `Use External Emojis`
     - `Add Reactions`
   - Copy the generated URL and open it in your browser to invite the bot to your Discord server.

### Step 2: Set Up Server Channel & Role
1. In your Discord server, create a text channel matching your configured `coordination_channel` (e.g., **`#5-stackers`**).
2. Create a server role matching your configured `roster_role` (e.g., **`LoL Squad`**) and assign it to the group of friends who play League.

### Step 3: Configure via Setup Wizard (Recommended)
Run `python3 setup_wizard.py` to generate `.env` and `config.json` interactively, or copy `.env.example` → `.env` and `config.example.json` → `config.json` manually:
```bash
cp .env.example .env
cp config.example.json config.json
```
Minimal `.env`:
```env
DISCORD_BOT_TOKEN=your_actual_bot_token_here
# Optional:
RIOT_API_KEY=
GITHUB_TOKEN=
```

### Step 4: Install Dependencies & Run
```bash
pip install -r requirements.txt
python bot.py
```
When started, the bot will log in, register slash commands, start the 15-minute reminder poller, and begin auto-tracking squad matches!

To restart the bot after making code changes (and automatically re-register slash commands with Discord only if command definitions changed):
```bash
# Windows (CMD / PowerShell)
.\relaunch.bat

# Cross-platform Python
python relaunch.py

# Optional flags:
#   --sync / --force-sync : Force Discord slash command re-registration even if unchanged
#   --check-only          : Inspect pending slash command changes without restarting
#   --stop-only           : Stop running bot.py instance(s) and exit
#   --foreground (-f)     : Keep bot running attached in the foreground terminal
```

---

## 🕹️ Command Reference (Restricted to `#5-stackers`)

| Command | Description |
| :--- | :--- |
| `/session [time_window]` | Propose a new session in `#5-stackers` using natural language (e.g. `'Tonight 8:30pm'`, `'Friday 9pm'`). Creates 1 living Session Card + 1 attached Session Thread. |
| `/edit-session <id> <new_time>` | Reschedule a planned session in-place on the Session Card and alert signed-up players in the Session Thread. |
| `/cancel-session <id>` | Cancel an active session in-place and archive its thread. |
| `/end-session <id>` | Conclude an active session in-place and archive its thread. |
| `/sessions [public]` | View active and recent sessions (ephemeral by default; set `public: True` to share). |
| `/queue-check [public]` | Check current Ranked 5s window status and next opening (ephemeral by default). |
| `/synergy <pair_type> [public]` | View duo chemistry across Botlane, Mid + Jungle, Top + Jungle, or Support + Jungle (ephemeral by default, links to the living Synergy Thread). |
| `/botlane [public]` | Quick shortcut to display Bot + Support duo chemistry ratings and win rates (ephemeral by default). |
| `/roster [public]` | View all server members who have the configured roster role, their linked Riot ID(s), and their match stats (ephemeral by default). |
| `/link-riot <riot_id> [public]` | Link one or more Riot IDs (`GameName#TagLine`, or comma-separated `Main#NA1, Alt#NA1`) to your Discord account. Running `/link-riot` with a new Riot ID adds it to your profile so all your accounts aggregate stats together. |
| `/sync-matches [public]` | Manually trigger an immediate Riot API check for recent squad matches and update living synergy threads. |
| `/log-match ... [public]` | Manually record a finished match outcome, botlane combo, KDA, and MVP, updating living synergy threads. |
| `/feedback [category]` | Open a modal form to submit a Bug Report, Feature Request, or UX idea that automatically creates a GitHub Issue on your configured repository (hidden/disabled if no `GITHUB_REPO` is configured). |

---

## 📜 Riot Developer Portal Application Description

When submitting an application for a **Personal API Key** / **Personal Project** on the [Riot Developer Portal](https://developer.riotgames.com/), you can use or adapt the template below for your product description fields:

```markdown
### Product Name
League 5-Stack Coordinator

### Product Type
Discord Bot / Community Gaming Tool (Personal / Non-Commercial)

### Product Summary
League 5-Stack Coordinator is a non-commercial Discord bot built for a private community of League of Legends players. It organizes 5-player game nights, manages starting and substitute rosters, evaluates game windows (such as Ranked 5s / Ranked Flex), and provides post-game team chemistry metrics (such as ADC & Support duo synergy ratings) without requiring manual statistical entry.

### Detailed Product Description & User Workflow
1. User Opt-In & Account Linking:
   - Players in our Discord server explicitly opt in by issuing `/link-riot riot_id:GameName#TagLine`.
   - The bot calls the `ACCOUNT-V1` endpoint to resolve the provided Riot ID to a permanent PUUID and stores this mapping in a local data store. No passwords, session tokens, or sensitive account credentials are ever requested or stored.

2. Match Detection & Post-Game Analytics:
   - When our Discord group organizes a 5-stack session, the bot monitors for newly concluded games involving the linked squad members.
   - Using the `MATCH-V5` endpoints, the bot fetches the most recent match IDs for linked players and retrieves match details.
   - If two or more linked squad members played on the same team (in Normals, Ranked Flex, Ranked 5s, or Clash), the bot extracts end-game metrics: team outcome (Win/Loss), champions played, role positions, K/D/A, and team kill participation.
   - Matches are indexed and de-duplicated by Riot's unique match ID to prevent duplicate requests and eliminate redundant processing.

3. Community Metrics & Synergy Tracking:
   - The bot calculates pairwise botlane chemistry (ADC + Support combined win rates, average KDA, and champion combinations) and updates an internal community leaderboard accessible via `/roster` and `/botlane`.
   - Match results are broadcast exclusively to a designated channel (`#5-stackers`) in our server as a summary embed.

### API Endpoints Used & Justification
- `ACCOUNT-V1` (`/riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}`):
  - Justification: Required to convert user-provided Riot IDs into immutable PUUIDs during the `/link-riot` command, ensuring tracking persists across summoner name changes.
- `MATCH-V5` (`/lol/match/v5/matches/by-puuid/{puuid}/ids`):
  - Justification: Used to poll recent match history (count: 5) for registered squad players to identify newly completed group matches.
- `MATCH-V5` (`/lol/match/v5/matches/{matchId}`):
  - Justification: Fetches the match statistics (participants, queueId, teamId, win/loss, role, kills, deaths, assists, championName) necessary to generate the post-match summary and compute duo synergy stats.

### Rate Limiting & Architecture
- Polling is throttled via an asynchronous task loop running once every 2 minutes.
- Only accounts that have explicitly linked their Riot ID are queried.
- All match IDs are locally cached, ensuring each match detail payload is requested only once.
- Total request volume averages under 10–15 calls per polling cycle, remaining well below Riot's personal development limit of 20 requests/second and 100 requests per 2 minutes.

### Riot Developer Policy & Terms of Service Compliance
- Non-Commercial: Free of charge, with no paywalls, subscriptions, donations, or advertisements.
- Competitive Integrity: Does not provide in-game overlays, live scouting, opponent MMR tracking, or real-time advantages during an active match.
- Privacy & Consent: Only collects data for users who voluntarily initiate the `/link-riot` command.
- Legal Disclaimer: Includes the mandatory Riot Games legal disclaimer on all documentation and Discord embeds.
```

---

## ⚖️ Legal Disclaimer
League 5-Stack Coordinator isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.


