#!/data/data/com.termux/files/usr/bin/sh
# Started by the termux-services (runit) service job-radar-agent-api, which restarts it if it
# stops and starts it again after a reboot. Listens on 127.0.0.1 only; see docs/agent-api.md.
set -eu

project_folder="$HOME/projects/job-radar-phone"
history_folder="$HOME/.local/share/job-radar-phone"
mkdir -p "$history_folder"

cd "$project_folder"
PYTHONPATH=src exec python -m job_radar_phone.serve_agent_api \
    --history "$history_folder/seen_job_postings.sqlite3"
