# Deploy 5-Stack Coordinator on Google Cloud ($0/mo Always Free)

This guided walkthrough deploys the **5-Stack Coordinator Discord Bot** to a persistent Google Cloud **`e2-micro`** VM (30 GB standard disk) using Docker Compose and **GCP Secret Manager**.

> **Why Compute Engine `e2-micro` instead of Cloud Run?**
> Discord bots keep an always-on outbound WebSocket connection and run background polling loops (`auto_match_tracker`, 15-minute reminders) while storing squad match history in `data/league_stats.json`. An Always-Free `e2-micro` VM runs 24/7 with persistent storage for **$0/month** in `us-central1`, `us-west1`, or `us-east1`.

---

## Step 1: Select a Google Cloud Project

Choose an existing GCP project (or create a new one) with billing enabled. Stay within `us-central1`, `us-west1`, or `us-east1` to remain inside the **Always Free** tier.

<walkthrough-project-setup billing="true"></walkthrough-project-setup>

---

## Step 2: Run the 1-Click Deploy Script

Run the interactive deployment script in Cloud Shell. It will:
1. Enable Compute Engine & Secret Manager APIs.
2. Prompt for your **Discord Bot Token** (plus optional **Riot API Key** and **GitHub Token**) and save them in **GCP Secret Manager** (never stored in VM metadata).
3. Create a least-privilege service account with read access only to those secrets.
4. Provision an **`e2-micro`** VM with a **30 GB** persistent disk and start the Docker container.

```bash
chmod +x deploy/gcp/*.sh
./deploy/gcp/deploy.sh
```

---

## Step 3: Verify the Bot Is Online

Wait ~2 minutes on first boot for Docker to install and build the container, then tail the live bot logs:

```bash
gcloud compute ssh five-stacker-lol --zone=us-central1-a \
  --command='cd /opt/5-stacker-lol && sudo docker compose logs -f'
```

Look for `Logged in as ...` and `Channel Lock Active: #...`.

---

## Updating or Rotating Secrets Later

- **Pull latest code & restart (preserves `data/league_stats.json`):**
  ```bash
  ./deploy/gcp/update.sh five-stacker-lol us-central1-a
  ```
- **Rotate a Riot API key or Discord token:** re-run `./deploy/gcp/deploy.sh` (it updates Secret Manager versions and restarts the container cleanly).

<walkthrough-conclusion-trophy></walkthrough-conclusion-trophy>
