#!/data/data/com.termux/files/usr/bin/sh
# Runs one job collection on the phone and appends its output to a log. Called by cron
# twice a day; can also be run by hand. Never reads or prints the bot token.
set -eu

project_folder="$HOME/projects/job-radar-phone"
history_folder="$HOME/.local/share/job-radar-phone"
log_folder="$HOME/.local/state/job-radar-phone"
mkdir -p "$history_folder" "$log_folder"

{
    echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') collection started"
    cd "$project_folder"
    PYTHONPATH=src python -m job_radar_phone.collect_job_postings_once \
        --history "$history_folder/seen_job_postings.sqlite3"
    echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') collection finished"
} >> "$log_folder/collection.log" 2>&1
