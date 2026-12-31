#!/usr/bin/env bash
# Idempotent VM bootstrap script for 5-Stack Coordinator on Debian 12 (GCP e2-micro).
# Reads non-secret config from instance metadata and secrets from GCP Secret Manager.

set -euo pipefail

APP_DIR="/opt/5-stacker-lol"
META_URL="http://metadata.google.internal/computeMetadata/v1/instance/attributes"

get_meta() {
  local key="$1"
  local default_val="${2:-}"
  local tmp_body http_code curl_rc=0

  tmp_body="$(mktemp)"
  http_code="$(curl -sS --retry 3 --retry-delay 2 -H "Metadata-Flavor: Google" \
    -o "$tmp_body" -w "%{http_code}" "${META_URL}/${key}")" || curl_rc=$?

  if [[ "$curl_rc" -ne 0 ]]; then
    rm -f "$tmp_body"
    echo "[5-Stacker Startup] ERROR: Failed to reach metadata server for key '${key}' (curl exit ${curl_rc})." >&2
    return 1
  fi

  if [[ "$http_code" == "200" ]]; then
    cat "$tmp_body"
    rm -f "$tmp_body"
    return 0
  elif [[ "$http_code" == "404" ]]; then
    rm -f "$tmp_body"
    printf '%s' "$default_val"
    return 0
  else
    rm -f "$tmp_body"
    echo "[5-Stacker Startup] ERROR: Metadata server returned HTTP ${http_code} for key '${key}'." >&2
    return 1
  fi
}

get_secret_strict() {
  local secret_name="$1"
  local label="$2"
  local val
  if [[ -z "$secret_name" ]]; then
    return 0
  fi
  if ! val="$(gcloud secrets versions access latest --secret="$secret_name")"; then
    echo "[5-Stacker Startup] ERROR: Could not read ${label} from Secret Manager (${secret_name})." >&2
    return 1
  fi
  if [[ -z "$val" ]]; then
    echo "[5-Stacker Startup] ERROR: ${label} is empty in Secret Manager (${secret_name})." >&2
    return 1
  fi
  printf '%s' "$val"
}

# 1. Ensure git and prerequisites are installed independently of Docker
if ! command -v git >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -y
  apt-get install -y ca-certificates curl gnupg git
fi

# 2. Ensure Docker Engine + Compose plugin are installed and daemon is active
if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -y
  apt-get install -y ca-certificates curl gnupg
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/debian/gpg | gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg
  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian \
    $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list
  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
fi
if ! systemctl is-active --quiet docker; then
  systemctl enable --now docker
fi

# 3. Fetch configuration from VM metadata (`app-config` file attribute)
REPO_URL="https://github.com/jgdclima/5-stacker-lol.git"
GIT_BRANCH="main"
GROUP_NAME="5-Stack Squad"
COORDINATION_CHANNEL="5-stackers"
ROSTER_ROLE="LoL Squad"
SERVER_TIMEZONE="America/New_York"
RIOT_REGION="americas"
GITHUB_REPO=""
DASHBOARD_LOCAL_SERVER="false"
SECRET_DISCORD="five-stacker-discord-token"
SECRET_RIOT=""
SECRET_GITHUB=""

APP_CONFIG_RAW="$(get_meta app-config '')"
if [[ -n "$APP_CONFIG_RAW" ]]; then
  while IFS='=' read -r cfg_key cfg_val; do
    case "$cfg_key" in
      REPO_URL) REPO_URL="$cfg_val" ;;
      GIT_BRANCH) GIT_BRANCH="$cfg_val" ;;
      GROUP_NAME) GROUP_NAME="$cfg_val" ;;
      COORDINATION_CHANNEL) COORDINATION_CHANNEL="$cfg_val" ;;
      ROSTER_ROLE) ROSTER_ROLE="$cfg_val" ;;
      SERVER_TIMEZONE) SERVER_TIMEZONE="$cfg_val" ;;
      RIOT_REGION) RIOT_REGION="$cfg_val" ;;
      GITHUB_REPO) GITHUB_REPO="$cfg_val" ;;
      DASHBOARD_LOCAL_SERVER) DASHBOARD_LOCAL_SERVER="$cfg_val" ;;
      SECRET_DISCORD) SECRET_DISCORD="$cfg_val" ;;
      SECRET_RIOT) SECRET_RIOT="$cfg_val" ;;
      SECRET_GITHUB) SECRET_GITHUB="$cfg_val" ;;
    esac
  done <<< "$APP_CONFIG_RAW"
fi

# 4. Clone or update repository while preserving persistent ./data
if [[ ! -d "${APP_DIR}/.git" ]]; then
  git clone --branch "$GIT_BRANCH" "$REPO_URL" "$APP_DIR"
else
  git -C "$APP_DIR" fetch origin "$GIT_BRANCH"
  git -C "$APP_DIR" checkout "$GIT_BRANCH"
  git -C "$APP_DIR" pull --ff-only origin "$GIT_BRANCH"
fi

mkdir -p "${APP_DIR}/data"

# 5. Pull configured secrets strictly from GCP Secret Manager and write 0600 .env
DISCORD_BOT_TOKEN="$(get_secret_strict "$SECRET_DISCORD" "DISCORD_BOT_TOKEN")"
if [[ -z "$DISCORD_BOT_TOKEN" ]]; then
  echo "[5-Stacker Startup] ERROR: DISCORD_BOT_TOKEN is empty in Secret Manager (${SECRET_DISCORD})." >&2
  exit 1
fi

RIOT_API_KEY="$(get_secret_strict "$SECRET_RIOT" "RIOT_API_KEY")"
GITHUB_TOKEN="$(get_secret_strict "$SECRET_GITHUB" "GITHUB_TOKEN")"

umask 077
cat > "${APP_DIR}/.env" <<EOF
DISCORD_BOT_TOKEN=${DISCORD_BOT_TOKEN}
RIOT_API_KEY=${RIOT_API_KEY}
GITHUB_TOKEN=${GITHUB_TOKEN}
GROUP_NAME=${GROUP_NAME}
COORDINATION_CHANNEL=${COORDINATION_CHANNEL}
ROSTER_ROLE=${ROSTER_ROLE}
SERVER_TIMEZONE=${SERVER_TIMEZONE}
RIOT_REGION=${RIOT_REGION}
GITHUB_REPO=${GITHUB_REPO}
DASHBOARD_LOCAL_SERVER=${DASHBOARD_LOCAL_SERVER}
DASHBOARD_PORT=8080
EOF
chmod 600 "${APP_DIR}/.env"

# 6. Build and launch container with restart: unless-stopped
cd "$APP_DIR"
docker compose up -d --build
echo "[5-Stacker Startup] Bot container is running."
