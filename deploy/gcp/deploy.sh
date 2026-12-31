#!/usr/bin/env bash
# Interactive 1-Click GCP Always-Free Deployment for 5-Stack Coordinator.
# Provisions a Compute Engine e2-micro VM (30GB pd-standard disk) with Docker Compose
# and stores Discord/Riot/GitHub secrets in GCP Secret Manager.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Defaults tuned for Google Cloud's Always Free tier:
# 1 e2-micro instance + 30 GB standard persistent disk in us-central1, us-west1, or us-east1.
DEFAULT_ZONE="us-central1-a"
DEFAULT_VM_NAME="five-stacker-lol"
DEFAULT_REPO_URL="https://github.com/jgdclima/5-stacker-lol.git"
DEFAULT_BRANCH="main"
SERVICE_ACCOUNT_ID="five-stacker-bot"

SECRET_DISCORD="five-stacker-discord-token"
SECRET_RIOT="five-stacker-riot-key"
SECRET_GITHUB="five-stacker-github-token"

TMP_META_CFG="$(mktemp)"
trap 'rm -f "$TMP_META_CFG"' EXIT

echo "================================================================"
echo "  5-Stack Coordinator — GCP Always-Free 1-Click Deployment"
echo "================================================================"
echo ""

if ! command -v gcloud >/dev/null 2>&1; then
  echo "Error: gcloud CLI not found. Run this script inside Google Cloud Shell or install Google Cloud SDK."
  exit 1
fi

# 1. Resolve GCP project
PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}"
if [[ -z "$PROJECT_ID" || "$PROJECT_ID" == "(unset)" ]]; then
  read -rp "GCP Project ID: " PROJECT_ID
else
  read -rp "GCP Project ID [${PROJECT_ID}]: " INPUT_PROJECT
  PROJECT_ID="${INPUT_PROJECT:-$PROJECT_ID}"
fi

if [[ -z "$PROJECT_ID" ]]; then
  echo "Error: A GCP Project ID is required."
  exit 1
fi
gcloud config set project "$PROJECT_ID" >/dev/null

# 2. Pick Always-Free zone & VM name
echo ""
echo "Always-Free eligible regions: us-central1 (e.g. us-central1-a), us-west1 (us-west1-b), us-east1 (us-east1-b)"
read -rp "Compute Engine Zone [${DEFAULT_ZONE}]: " ZONE
ZONE="${ZONE:-$DEFAULT_ZONE}"

case "$ZONE" in
  us-central1-*|us-west1-*|us-east1-*) ;;
  *)
    echo "Warning: '$ZONE' is outside Google Cloud's Always-Free e2-micro regions (us-central1, us-west1, us-east1) and may incur charges."
    ;;
esac

read -rp "VM Instance Name [${DEFAULT_VM_NAME}]: " VM_NAME
VM_NAME="${VM_NAME:-$DEFAULT_VM_NAME}"

read -rp "Git Repository URL [${DEFAULT_REPO_URL}]: " REPO_URL
REPO_URL="${REPO_URL:-$DEFAULT_REPO_URL}"

read -rp "Git Branch [${DEFAULT_BRANCH}]: " GIT_BRANCH
GIT_BRANCH="${GIT_BRANCH:-$DEFAULT_BRANCH}"

# 3. Collect secrets securely (stored in Secret Manager, never in VM metadata)
echo ""
echo "--- Secrets (stored in GCP Secret Manager) ---"
read -rsp "Discord Bot Token (required): " DISCORD_BOT_TOKEN
echo ""
if [[ -z "$DISCORD_BOT_TOKEN" ]]; then
  echo "Error: DISCORD_BOT_TOKEN cannot be empty."
  exit 1
fi

read -rsp "Riot API Key (optional, press Enter to skip): " RIOT_API_KEY
echo ""

read -rsp "GitHub Token for Pages/Feedback (optional, press Enter to skip): " GITHUB_TOKEN
echo ""

# 4. Collect non-secret squad settings
echo ""
echo "--- Squad Configuration ---"
read -rp "Squad / Group Name [5-Stack Squad]: " GROUP_NAME
GROUP_NAME="${GROUP_NAME:-5-Stack Squad}"

read -rp "Discord Coordination Channel (without #) [5-stackers]: " COORDINATION_CHANNEL
COORDINATION_CHANNEL="${COORDINATION_CHANNEL:-5-stackers}"
COORDINATION_CHANNEL="${COORDINATION_CHANNEL#\#}"

read -rp "Discord Roster Role (without @) [LoL Squad]: " ROSTER_ROLE
ROSTER_ROLE="${ROSTER_ROLE:-LoL Squad}"
ROSTER_ROLE="${ROSTER_ROLE#@}"

read -rp "Server Timezone [America/New_York]: " SERVER_TIMEZONE
SERVER_TIMEZONE="${SERVER_TIMEZONE:-America/New_York}"

read -rp "Riot Routing Region (americas/europe/asia/sea) [americas]: " RIOT_REGION
RIOT_REGION="${RIOT_REGION:-americas}"

read -rp "GitHub Repo for Pages/Feedback (owner/repo, optional) []: " GITHUB_REPO
GITHUB_REPO="${GITHUB_REPO:-}"

validate_dashboard_source_ranges() {
  local raw="$1"
  local cleaned="${raw//[[:space:]]/}"
  if [[ -z "$cleaned" ]]; then
    return 1
  fi
  # Reject leading/trailing or empty comma segments
  if [[ "$cleaned" == ,* || "$cleaned" == *, || "$cleaned" == *,,* ]]; then
    return 1
  fi

  local IFS=','
  local -a cidrs
  read -r -a cidrs <<< "$cleaned"
  if [[ "${#cidrs[@]}" -eq 0 ]]; then
    return 1
  fi

  local cidr o1 o2 o3 o4 prefix octet
  for cidr in "${cidrs[@]}"; do
    if [[ ! "$cidr" =~ ^([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})/([0-9]{1,2})$ ]]; then
      return 1
    fi
    o1="${BASH_REMATCH[1]}"
    o2="${BASH_REMATCH[2]}"
    o3="${BASH_REMATCH[3]}"
    o4="${BASH_REMATCH[4]}"
    prefix="${BASH_REMATCH[5]}"

    for octet in "$o1" "$o2" "$o3" "$o4"; do
      if [[ "$octet" =~ ^0[0-9]+$ ]] || (( 10#$octet < 0 || 10#$octet > 255 )); then
        return 1
      fi
    done
    # Require /16..32 to prevent wildcard or split-internet ranges (e.g. 0.0.0.0/0, 0.0.0.0/1,128.0.0.0/1)
    if [[ "$prefix" =~ ^0[0-9]+$ ]] || (( 10#$prefix < 16 || 10#$prefix > 32 )); then
      return 1
    fi
  done
  return 0
}

DASHBOARD_LOCAL_SERVER="false"
DASHBOARD_SOURCE_RANGES=""
read -rp "Expose built-in web dashboard on port 8080? (y/N) [N]: " EXPOSE_DASH
if [[ "${EXPOSE_DASH,,}" == "y" || "${EXPOSE_DASH,,}" == "yes" ]]; then
  DASHBOARD_LOCAL_SERVER="true"
  echo ""
  echo "Note: The built-in dashboard has no authentication. Enter valid IPv4 CIDRs with"
  echo "prefix /16 to /32 (e.g. 203.0.113.10/32). Broad/wildcard ranges (0.0.0.0/0, /1, etc.)"
  echo "are rejected — use GitHub Pages for a public privacy-sanitized dashboard."
  DETECTED_IP="$(curl -sf --max-time 3 https://checkip.amazonaws.com 2>/dev/null | tr -d '[:space:]' || true)"
  DEFAULT_CIDR="${DETECTED_IP:+${DETECTED_IP}/32}"
  while [[ -z "$DASHBOARD_SOURCE_RANGES" ]]; do
    if [[ -n "$DEFAULT_CIDR" ]]; then
      read -rp "Allowed trusted IPv4 CIDR(s) for port 8080 [${DEFAULT_CIDR}]: " INPUT_CIDR
      CANDIDATE_CIDRS="${INPUT_CIDR:-$DEFAULT_CIDR}"
    else
      read -rp "Allowed trusted IPv4 CIDR(s) for port 8080 (required, e.g. 203.0.113.10/32): " CANDIDATE_CIDRS
    fi
    CANDIDATE_CIDRS="${CANDIDATE_CIDRS//[[:space:]]/}"
    if ! validate_dashboard_source_ranges "$CANDIDATE_CIDRS"; then
      echo "Error: Invalid or overly broad CIDR(s). Provide comma-separated IPv4 CIDRs with prefix /16-/32 (e.g. 203.0.113.10/32)."
      continue
    fi
    DASHBOARD_SOURCE_RANGES="$CANDIDATE_CIDRS"
  done
fi

# 5. Enable required GCP APIs
echo ""
echo "[1/5] Enabling Compute Engine and Secret Manager APIs..."
gcloud services enable compute.googleapis.com secretmanager.googleapis.com --project="$PROJECT_ID"

# 6. Create dedicated least-privilege service account
SA_EMAIL="${SERVICE_ACCOUNT_ID}@${PROJECT_ID}.iam.gserviceaccount.com"
echo "[2/5] Configuring least-privilege service account (${SA_EMAIL})..."
if ! gcloud iam service-accounts describe "$SA_EMAIL" --project="$PROJECT_ID" >/dev/null 2>&1; then
  gcloud iam service-accounts create "$SERVICE_ACCOUNT_ID" \
    --display-name="5-Stack Coordinator Discord Bot" \
    --project="$PROJECT_ID"
fi

upsert_secret() {
  local secret_name="$1"
  local secret_value="$2"

  if ! gcloud secrets describe "$secret_name" --project="$PROJECT_ID" >/dev/null 2>&1; then
    gcloud secrets create "$secret_name" \
      --replication-policy="automatic" \
      --project="$PROJECT_ID" >/dev/null
  fi

  printf '%s' "$secret_value" | gcloud secrets versions add "$secret_name" \
    --data-file=- \
    --project="$PROJECT_ID" >/dev/null

  gcloud secrets add-iam-policy-binding "$secret_name" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="roles/secretmanager.secretAccessor" \
    --project="$PROJECT_ID" >/dev/null
}

bind_existing_secret_if_usable() {
  local secret_name="$1"
  if ! gcloud secrets describe "$secret_name" --project="$PROJECT_ID" >/dev/null 2>&1; then
    return 1
  fi
  local latest_state
  latest_state="$(gcloud secrets versions describe latest \
    --secret="$secret_name" \
    --format="value(state)" \
    --project="$PROJECT_ID" 2>/dev/null || true)"
  if [[ "$latest_state" != "ENABLED" ]]; then
    echo "Warning: Existing secret '${secret_name}' has latest version state '${latest_state:-MISSING}' (not ENABLED); skipping it." >&2
    return 1
  fi
  if ! gcloud secrets add-iam-policy-binding "$secret_name" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="roles/secretmanager.secretAccessor" \
    --project="$PROJECT_ID" >/dev/null; then
    echo "Warning: Could not grant Secret Manager access for existing secret '${secret_name}'; skipping it." >&2
    return 1
  fi
  return 0
}

echo "[3/5] Storing secrets in GCP Secret Manager..."
upsert_secret "$SECRET_DISCORD" "$DISCORD_BOT_TOKEN"

SECRET_RIOT_REF=""
if [[ -n "$RIOT_API_KEY" ]]; then
  upsert_secret "$SECRET_RIOT" "$RIOT_API_KEY"
  SECRET_RIOT_REF="$SECRET_RIOT"
elif bind_existing_secret_if_usable "$SECRET_RIOT"; then
  SECRET_RIOT_REF="$SECRET_RIOT"
fi

SECRET_GITHUB_REF=""
if [[ -n "$GITHUB_TOKEN" ]]; then
  upsert_secret "$SECRET_GITHUB" "$GITHUB_TOKEN"
  SECRET_GITHUB_REF="$SECRET_GITHUB"
elif bind_existing_secret_if_usable "$SECRET_GITHUB"; then
  SECRET_GITHUB_REF="$SECRET_GITHUB"
fi

# Write non-secret config to a metadata file so commas, '@', spaces, or '=' in values never split pairs
cat > "$TMP_META_CFG" <<EOF
REPO_URL=${REPO_URL}
GIT_BRANCH=${GIT_BRANCH}
GROUP_NAME=${GROUP_NAME}
COORDINATION_CHANNEL=${COORDINATION_CHANNEL}
ROSTER_ROLE=${ROSTER_ROLE}
SERVER_TIMEZONE=${SERVER_TIMEZONE}
RIOT_REGION=${RIOT_REGION}
GITHUB_REPO=${GITHUB_REPO}
DASHBOARD_LOCAL_SERVER=${DASHBOARD_LOCAL_SERVER}
SECRET_DISCORD=${SECRET_DISCORD}
SECRET_RIOT=${SECRET_RIOT_REF}
SECRET_GITHUB=${SECRET_GITHUB_REF}
EOF

# 7. Create or update the Always-Free e2-micro VM
TAGS_ARG="five-stacker-bot"
if [[ "$DASHBOARD_LOCAL_SERVER" == "true" ]]; then
  TAGS_ARG="five-stacker-bot,five-stacker-dashboard"
fi

echo "[4/5] Provisioning e2-micro VM '${VM_NAME}' in ${ZONE}..."
if gcloud compute instances describe "$VM_NAME" --zone="$ZONE" --project="$PROJECT_ID" >/dev/null 2>&1; then
  echo "Instance '${VM_NAME}' already exists — updating metadata, tags, and startup script..."
  gcloud compute instances add-metadata "$VM_NAME" \
    --zone="$ZONE" \
    --project="$PROJECT_ID" \
    --metadata-from-file="startup-script=${SCRIPT_DIR}/vm-startup.sh,app-config=${TMP_META_CFG}"
  if [[ "$DASHBOARD_LOCAL_SERVER" == "true" ]]; then
    gcloud compute instances add-tags "$VM_NAME" \
      --zone="$ZONE" \
      --project="$PROJECT_ID" \
      --tags="five-stacker-dashboard" >/dev/null
  else
    gcloud compute instances remove-tags "$VM_NAME" \
      --zone="$ZONE" \
      --project="$PROJECT_ID" \
      --tags="five-stacker-dashboard" >/dev/null 2>&1 || true
  fi
  if ! gcloud compute ssh "$VM_NAME" --zone="$ZONE" --project="$PROJECT_ID" \
    --command="sudo google_metadata_script_runner startup"; then
    echo "Warning: Could not SSH into '${VM_NAME}' (it may be stopped or still booting). Updated metadata will apply on next boot."
  fi
else
  gcloud compute instances create "$VM_NAME" \
    --zone="$ZONE" \
    --project="$PROJECT_ID" \
    --machine-type="e2-micro" \
    --image-family="debian-12" \
    --image-project="debian-cloud" \
    --boot-disk-size="30GB" \
    --boot-disk-type="pd-standard" \
    --service-account="$SA_EMAIL" \
    --scopes="https://www.googleapis.com/auth/cloud-platform" \
    --tags="$TAGS_ARG" \
    --metadata-from-file="startup-script=${SCRIPT_DIR}/vm-startup.sh,app-config=${TMP_META_CFG}"
fi

# 8. Optional firewall rule restricted to explicit source CIDRs if local web dashboard is enabled
if [[ "$DASHBOARD_LOCAL_SERVER" == "true" ]]; then
  echo "[5/5] Ensuring firewall rule for port 8080 restricted to ${DASHBOARD_SOURCE_RANGES}..."
  if gcloud compute firewall-rules describe allow-five-stacker-dashboard --project="$PROJECT_ID" >/dev/null 2>&1; then
    gcloud compute firewall-rules update allow-five-stacker-dashboard \
      --project="$PROJECT_ID" \
      --allow="tcp:8080" \
      --source-ranges="$DASHBOARD_SOURCE_RANGES" \
      --target-tags="five-stacker-dashboard" >/dev/null
  else
    gcloud compute firewall-rules create allow-five-stacker-dashboard \
      --project="$PROJECT_ID" \
      --allow="tcp:8080" \
      --source-ranges="$DASHBOARD_SOURCE_RANGES" \
      --target-tags="five-stacker-dashboard" \
      --description="Allow restricted HTTP access to 5-Stack Coordinator built-in web dashboard"
  fi
else
  echo "[5/5] Built-in dashboard disabled (zero inbound ports exposed)."
fi

EXTERNAL_IP="$(gcloud compute instances describe "$VM_NAME" --zone="$ZONE" --project="$PROJECT_ID" --format='get(networkInterfaces[0].accessConfigs[0].natIP)' 2>/dev/null || true)"

echo ""
echo "================================================================"
echo "  Deployment kicked off! First boot takes ~2 minutes to build."
echo "================================================================"
echo "  VM Name : ${VM_NAME} (${ZONE}, e2-micro)"
echo "  IP      : ${EXTERNAL_IP:-pending}"
if [[ "$DASHBOARD_LOCAL_SERVER" == "true" && -n "$EXTERNAL_IP" ]]; then
  echo "  Web UI  : http://${EXTERNAL_IP}:8080 (allowed CIDRs: ${DASHBOARD_SOURCE_RANGES})"
fi
echo ""
echo "Useful commands:"
echo "  Watch startup logs : gcloud compute ssh ${VM_NAME} --zone=${ZONE} --command='sudo journalctl -u google-startup-scripts.service -f'"
echo "  Watch bot logs     : gcloud compute ssh ${VM_NAME} --zone=${ZONE} --command='cd /opt/5-stacker-lol && sudo docker compose logs -f'"
echo "  Update later       : ./deploy/gcp/update.sh ${VM_NAME} ${ZONE}"
echo "  Tear down VM       : gcloud compute instances delete ${VM_NAME} --zone=${ZONE}"
