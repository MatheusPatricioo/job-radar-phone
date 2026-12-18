#!/data/data/com.termux/files/usr/bin/sh
# Runs one job collection on the phone and appends its output to a log. Called by cron
# twice a day; can also be run by hand. The Telegram token and chat id are read by Python
# from ~/.config/job-radar-phone (mode 600) and never printed.
set -eu

project_folder="$HOME/projects/job-radar-phone"
history_folder="$HOME/.local/share/job-radar-phone"
log_folder="$HOME/.local/state/job-radar-phone"
mkdir -p "$history_folder" "$log_folder"

{
    echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') collection started"
    cd "$project_folder"
    PYTHONPATH=src python -m job_radar_phone.collect_job_postings_once \
        --history "$history_folder/seen_job_postings.sqlite3" --send-to-telegram
    echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') collection finished"
} >> "$log_folder/collection.log" 2>&1
