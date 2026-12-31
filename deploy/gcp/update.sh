#!/usr/bin/env bash
# Pulls latest git commits, refreshes secrets from GCP Secret Manager,
# and rebuilds the 5-Stack Coordinator Docker container without touching ./data.

set -euo pipefail

VM_NAME="${1:-five-stacker-lol}"
ZONE="${2:-us-central1-a}"
PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}"

if [[ -z "$PROJECT_ID" || "$PROJECT_ID" == "(unset)" ]]; then
  echo "Error: Set a GCP project first (gcloud config set project YOUR_PROJECT_ID)."
  exit 1
fi

echo "Updating '${VM_NAME}' (${ZONE}) in project '${PROJECT_ID}'..."
gcloud compute ssh "$VM_NAME" \
  --zone="$ZONE" \
  --project="$PROJECT_ID" \
  --command="sudo google_metadata_script_runner startup && cd /opt/5-stacker-lol && sudo docker compose ps"
