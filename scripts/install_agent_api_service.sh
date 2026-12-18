#!/data/data/com.termux/files/usr/bin/sh
# Installs the agent API as a termux-services (runit) service, so it restarts when it stops
# and starts again after a reboot (Termux:Boot runs start-services.sh). Run once on the phone.
# Needs ~/.config/job-radar-phone/agent_api_key (mode 600) to exist first.
set -eu

service_folder="$PREFIX/var/service/job-radar-agent-api"
project_folder="$HOME/projects/job-radar-phone"

mkdir -p "$service_folder/log"
printf '#!/data/data/com.termux/files/usr/bin/sh\nexec 2>&1\nexec sh %s/scripts/run_agent_api_service.sh\n' \
    "$project_folder" > "$service_folder/run"
chmod 700 "$service_folder/run"
ln -sf "$PREFIX/share/termux-services/svlogger" "$service_folder/log/run"

export SVDIR="$PREFIX/var/service"
sv-enable job-radar-agent-api
sv up job-radar-agent-api
