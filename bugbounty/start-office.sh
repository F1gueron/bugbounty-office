#!/usr/bin/env bash
# The bug-bounty office in one command: refresh the targets file, grow the dormitory if new
# programs came in, start the office if it is not running, and open it in the browser.
#
#   bugbounty/start-office.sh
#
# Zero requests to any target: the exporter reads the workspace's folders, gen_dorm.py writes the
# office's plan JSON, and the office only serves what those two leave. All of them read the office
# config ($BB_OFFICE_CONFIG, else ~/.config/bugbounty-office/config.json, else the defaults).
#
# The exporter is the config's exporter.command (bugbounty/export.py by default), run in the
# workspace, as the office's own routes run the detector: a tool of your own that writes the
# targets file runs here instead of the kit's, and a path relative to the workspace works.
#
# With the same number of targets and the same room names gen_dorm.py writes nothing; if someone
# edited the plan by hand, or a room the config names is not on the plan, it stops and says why.
# The office then starts with the plan it already has, and this says so: the dormitory is a
# convenience, not a gate.
set -euo pipefail
# Turborepo, which runs `npm run dev`, sends anonymous usage telemetry and checks for a newer
# version of itself unless these tell it not to. npm's own check for a newer npm is off through
# the checkout's .npmrc, which also reaches the npm that Turborepo starts in apps/office: a
# variable exported here would not.
export TURBO_TELEMETRY_DISABLED=1 TURBO_NO_UPDATE_NOTIFIER=1

KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$KIT")"
# Oddboro's port, fixed: `npm run dev` goes through Turborepo, which hands the office
# only the variables turbo.json names, and ODDBORO_PORT is not one of them.
URL="http://127.0.0.1:4500/"
LOG_DIR="${HOME}/.oddboro"

python3 "$KIT/office_config.py" --run-exporter
if ! python3 "$KIT/gen_dorm.py" --repo "$REPO"; then
  echo "warning: the dormitory was not resized (see above); the office starts with the plan it has" >&2
fi

if ! curl -s -o /dev/null --max-time 2 "$URL"; then
  mkdir -p "$LOG_DIR"
  echo "starting the office in $REPO (log: $LOG_DIR/office-dev.log)"
  (cd "$REPO" && nohup npm run dev > "$LOG_DIR/office-dev.log" 2>&1 &)
  for _ in $(seq 1 120); do
    curl -s -o /dev/null --max-time 2 "$URL" && break
    sleep 1
  done
fi

if command -v open > /dev/null 2>&1; then
  open "$URL"
elif command -v xdg-open > /dev/null 2>&1; then
  xdg-open "$URL"
else
  echo "the office is at $URL"
fi
