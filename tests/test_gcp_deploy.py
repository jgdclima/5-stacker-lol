from __future__ import annotations

import os
import shutil
import subprocess
import unittest


class TestGcpOneClickDeployment(unittest.TestCase):
    DEPLOY_FILES = (
        os.path.join("deploy", "gcp", "deploy.sh"),
        os.path.join("deploy", "gcp", "vm-startup.sh"),
        os.path.join("deploy", "gcp", "update.sh"),
        os.path.join("deploy", "gcp", "tutorial.md"),
    )

    def test_gcp_deploy_files_exist_and_readme_links_cloud_shell_tutorial(self):
        for rel_path in self.DEPLOY_FILES:
            self.assertTrue(os.path.exists(rel_path), f"Missing {rel_path}")
            self.assertGreater(os.path.getsize(rel_path), 0, f"Empty {rel_path}")

        with open("README.md", "r", encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("shell.cloud.google.com/cloudshell/editor", readme)
        self.assertIn("cloudshell_tutorial=deploy/gcp/tutorial.md", readme)

    def test_deploy_scripts_use_always_free_defaults_secret_manager_and_restricted_firewall(self):
        with open(os.path.join("deploy", "gcp", "deploy.sh"), "r", encoding="utf-8") as f:
            deploy_sh = f.read()
        self.assertIn('--machine-type="e2-micro"', deploy_sh)
        self.assertIn('--boot-disk-size="30GB"', deploy_sh)
        self.assertIn('--boot-disk-type="pd-standard"', deploy_sh)
        self.assertIn("roles/secretmanager.secretAccessor", deploy_sh)
        # Firewall rule must require explicit --source-ranges validated as /16-/32 IPv4 CIDRs
        self.assertIn('--source-ranges="$DASHBOARD_SOURCE_RANGES"', deploy_sh)
        self.assertIn("validate_dashboard_source_ranges", deploy_sh)
        # Existing optional secrets must bind secretAccessor and verify the latest version is ENABLED before referencing
        self.assertIn("bind_existing_secret_if_usable", deploy_sh)
        self.assertIn("versions describe latest", deploy_sh)
        self.assertIn('"$latest_state" != "ENABLED"', deploy_sh)
        # Non-secret config passed via metadata file (immune to ',' or '@' delimiter splitting)
        self.assertIn("app-config=${TMP_META_CFG}", deploy_sh)
        self.assertNotIn("^@^", deploy_sh)
        # Stopped VM SSH failure and final IP lookup failure must not abort script prematurely
        self.assertIn("if ! gcloud compute ssh", deploy_sh)
        self.assertIn("natIP)' 2>/dev/null || true", deploy_sh)
        # Raw tokens must never be passed via VM metadata
        self.assertNotIn("DISCORD_BOT_TOKEN=", deploy_sh)
        self.assertNotIn("discord-token=${DISCORD_BOT_TOKEN}", deploy_sh)

        with open(os.path.join("deploy", "gcp", "vm-startup.sh"), "r", encoding="utf-8") as f:
            startup_sh = f.read()
        self.assertIn("gcloud secrets versions access latest", startup_sh)
        self.assertIn("chmod 600", startup_sh)
        self.assertIn("docker compose up -d --build", startup_sh)
        # git installed independently of Docker; Docker + compose plugin + daemon repaired independently
        self.assertIn("if ! command -v git", startup_sh)
        self.assertIn("! docker compose version", startup_sh)
        self.assertIn("systemctl is-active --quiet docker", startup_sh)
        # Metadata errors distinguished from 404; configured secret read errors not swallowed
        self.assertIn('http_code" == "404"', startup_sh)
        self.assertIn("get_secret_strict", startup_sh)

    def test_bash_scripts_pass_syntax_check(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not available on host")
        for script in (
            os.path.join("deploy", "gcp", "deploy.sh"),
            os.path.join("deploy", "gcp", "vm-startup.sh"),
            os.path.join("deploy", "gcp", "update.sh"),
        ):
            res = subprocess.run([bash, "-n", script], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"bash -n failed for {script}: {res.stderr}")

    def test_vm_startup_get_meta_distinguishes_404_from_transport_error(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not available on host")

        # Extract get_meta and test with a mocked curl returning 404 vs curl exit 7 (transport failure)
        probe = r'''
set -euo pipefail
source <(sed -n '/^get_meta()/,/^}/p' deploy/gcp/vm-startup.sh)
META_URL="http://127.0.0.1"

curl() {
  local out_file=""
  while [[ $# -gt 0 ]]; do
    if [[ "$1" == "-o" ]]; then out_file="$2"; shift 2; else shift; fi
  done
  if [[ "$MOCK_MODE" == "200" ]]; then
    printf 'Team @ Night, Inc.' > "$out_file"
    printf '200'
    return 0
  elif [[ "$MOCK_MODE" == "404" ]]; then
    printf '404'
    return 0
  elif [[ "$MOCK_MODE" == "500" ]]; then
    printf '500'
    return 0
  else
    return 7
  fi
}

MOCK_MODE=200 val200="$(get_meta app-config default)"
[[ "$val200" == "Team @ Night, Inc." ]]

MOCK_MODE=404 val404="$(get_meta app-config fallback_val)"
[[ "$val404" == "fallback_val" ]]

if MOCK_MODE=500 get_meta app-config fallback_val >/dev/null 2>&1; then
  echo "ERROR: HTTP 500 should fail" >&2
  exit 1
fi

if MOCK_MODE=err get_meta app-config fallback_val >/dev/null 2>&1; then
  echo "ERROR: curl error should fail" >&2
  exit 1
fi
'''
        res = subprocess.run([bash, "-c", probe], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"get_meta behavior check failed: {res.stderr}")

    def test_vm_startup_get_secret_strict_fails_on_error_or_empty(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not available on host")

        probe = r'''
set -euo pipefail
source <(sed -n '/^get_secret_strict()/,/^}/p' deploy/gcp/vm-startup.sh)

gcloud() {
  if [[ "$MOCK_SECRET" == "ok" ]]; then
    printf 'RGAPI-valid'
    return 0
  elif [[ "$MOCK_SECRET" == "empty" ]]; then
    printf ''
    return 0
  else
    return 1
  fi
}

# Empty secret name means optional secret was not configured -> succeeds with empty string
out_skip="$(get_secret_strict "" "RIOT_API_KEY")"
[[ -z "$out_skip" ]]

MOCK_SECRET=ok out_ok="$(get_secret_strict "five-stacker-riot-key" "RIOT_API_KEY")"
[[ "$out_ok" == "RGAPI-valid" ]]

if MOCK_SECRET=empty get_secret_strict "five-stacker-riot-key" "RIOT_API_KEY" >/dev/null 2>&1; then
  echo "ERROR: empty configured secret should fail" >&2
  exit 1
fi

if MOCK_SECRET=err get_secret_strict "five-stacker-riot-key" "RIOT_API_KEY" >/dev/null 2>&1; then
  echo "ERROR: unreadable configured secret should fail" >&2
  exit 1
fi
'''
        res = subprocess.run([bash, "-c", probe], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"get_secret_strict check failed: {res.stderr}")

    def test_deploy_validate_dashboard_source_ranges_rejects_malformed_and_broad_cidrs(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not available on host")

        probe = r'''
set -euo pipefail
source <(sed -n '/^validate_dashboard_source_ranges()/,/^}/p' deploy/gcp/deploy.sh)

# Valid /16-/32 IPv4 CIDRs
validate_dashboard_source_ranges "203.0.113.10/32"
validate_dashboard_source_ranges "198.51.100.0/24, 203.0.113.10/32"
validate_dashboard_source_ranges "10.20.0.0/16"

# Malformed, wildcard, and split-wildcard bypass CIDRs must fail
for bad in \
  "" \
  "203.0.113.10" \
  "not-a-cidr" \
  "999.0.0.1/32" \
  "203.0.113.10/33" \
  "203.0.113.10/32," \
  "0.0.0.0/0" \
  "::/0" \
  "0.0.0.0/1,128.0.0.0/1" \
  "10.0.0.0/8"; do
  if validate_dashboard_source_ranges "$bad"; then
    echo "ERROR: expected rejection for '$bad'" >&2
    exit 1
  fi
done
'''
        res = subprocess.run([bash, "-c", probe], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"CIDR validation check failed: {res.stderr}")

    def test_deploy_bind_existing_secret_checks_latest_version_state(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not available on host")

        probe = r'''
set -euo pipefail
source <(sed -n '/^bind_existing_secret_if_usable()/,/^}/p' deploy/gcp/deploy.sh)
PROJECT_ID="test-proj"
SA_EMAIL="sa@test-proj.iam.gserviceaccount.com"
IAM_CALLED=0

gcloud() {
  if [[ "$1" == "secrets" && "$2" == "describe" ]]; then
    return 0
  elif [[ "$1" == "secrets" && "$2" == "versions" && "$3" == "describe" && "$4" == "latest" ]]; then
    if [[ "$MOCK_LATEST_STATE" == "ERR" ]]; then
      return 1
    fi
    printf '%s' "$MOCK_LATEST_STATE"
    return 0
  elif [[ "$1" == "secrets" && "$2" == "versions" && "$3" == "list" ]]; then
    # Simulate an older ENABLED version being present
    printf 'projects/123/secrets/s/versions/1'
    return 0
  elif [[ "$1" == "secrets" && "$2" == "add-iam-policy-binding" ]]; then
    IAM_CALLED=1
    return "${MOCK_IAM_RC:-0}"
  fi
  return 1
}

# Older version ENABLED, but latest DISABLED -> must skip without binding IAM
IAM_CALLED=0
if MOCK_LATEST_STATE=DISABLED bind_existing_secret_if_usable "five-stacker-riot-key" 2>/dev/null; then
  echo "ERROR: DISABLED latest version should not bind" >&2
  exit 1
fi
[[ "$IAM_CALLED" -eq 0 ]]

# latest DESTROYED or describe error -> must skip without binding IAM
IAM_CALLED=0
if MOCK_LATEST_STATE=DESTROYED bind_existing_secret_if_usable "five-stacker-riot-key" 2>/dev/null; then
  echo "ERROR: DESTROYED latest version should not bind" >&2
  exit 1
fi
[[ "$IAM_CALLED" -eq 0 ]]

IAM_CALLED=0
if MOCK_LATEST_STATE=ERR bind_existing_secret_if_usable "five-stacker-riot-key" 2>/dev/null; then
  echo "ERROR: missing latest version should not bind" >&2
  exit 1
fi
[[ "$IAM_CALLED" -eq 0 ]]

# latest ENABLED + IAM grant fails -> must return 1
if MOCK_LATEST_STATE=ENABLED MOCK_IAM_RC=1 bind_existing_secret_if_usable "five-stacker-riot-key" 2>/dev/null; then
  echo "ERROR: failed IAM grant should not bind" >&2
  exit 1
fi

# latest ENABLED + IAM grant succeeds -> must bind and return 0
IAM_CALLED=0
MOCK_LATEST_STATE=ENABLED MOCK_IAM_RC=0 bind_existing_secret_if_usable "five-stacker-riot-key"
[[ "$IAM_CALLED" -eq 1 ]]
'''
        res = subprocess.run([bash, "-c", probe], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"bind_existing_secret_if_usable check failed: {res.stderr}")

    def test_deploy_bind_existing_secret_returns_failure_when_iam_binding_fails(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not available on host")

        probe = r'''
set -euo pipefail
source <(sed -n '/^bind_existing_secret_if_usable()/,/^}/p' deploy/gcp/deploy.sh)
PROJECT_ID="demo-proj"
SA_EMAIL="five-stacker-bot@demo-proj.iam.gserviceaccount.com"

gcloud() {
  if [[ "$1" == "secrets" && "$2" == "describe" ]]; then
    return 0
  elif [[ "$1" == "secrets" && "$2" == "versions" && "$3" == "describe" && "$4" == "latest" ]]; then
    printf 'ENABLED\n'
    return 0
  elif [[ "$1" == "secrets" && "$2" == "add-iam-policy-binding" ]]; then
    return "$MOCK_IAM_RC"
  fi
  return 1
}

# Simulate elif condition (where set -e is disabled inside the function body)
MOCK_IAM_RC=1
if bind_existing_secret_if_usable "five-stacker-riot-key" 2>/dev/null; then
  echo "ERROR: expected failure when IAM binding fails" >&2
  exit 1
fi

MOCK_IAM_RC=0
if ! bind_existing_secret_if_usable "five-stacker-riot-key"; then
  echo "ERROR: expected success when IAM binding succeeds" >&2
  exit 1
fi
'''
        res = subprocess.run([bash, "-c", probe], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"bind_existing_secret_if_usable check failed: {res.stderr}")


if __name__ == "__main__":
    unittest.main()
