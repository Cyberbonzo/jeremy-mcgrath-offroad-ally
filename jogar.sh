#!/usr/bin/env bash
set -euo pipefail
root="$(dirname -- "$(readlink -f -- "$0")")"
cd "$root"
exec 9>"$root/.launch.lock"
flock -n 9 || exit 0
export STEAM_COMPAT_CLIENT_INSTALL_PATH="${STEAM_COMPAT_CLIENT_INSTALL_PATH:-$HOME/.local/share/Steam}"
export STEAM_COMPAT_DATA_PATH="$root/compatdata"
export WINEDEBUG=-all
mkdir -p logs compatdata
unset LD_PRELOAD
proton="${JMO_PROTON:-$STEAM_COMPAT_CLIENT_INSTALL_PATH/compatibilitytools.d/GE-Proton11-19/proton}"
[[ -x "$proton" ]] || { echo 'Set JMO_PROTON to the full path of your proton executable.' >&2; exit 1; }
mask=$(cat content-mask.txt)
[[ "$mask" =~ ^[0-9]+$ ]] || exit 1
python3 "$root/saveguard.py" start
python3 "$root/saveguard.py" watch "$$" 9>&- </dev/null >> logs/backup.log 2>&1 &
exec "$proton" waitforexitandrun "$root/JMO.exe" --title.game_root=game --kernel.license_mask="$mask" --gpu.driver=vulkan --ui.resolution=1920x1080 --ui.fullscreen=true --ui.video_mode_refresh_rate=60 --gpu.anisotropic_override=5 --gpu.xenos.swap_post_effect=fxaa --gpu.vsync=true --gpu.vblank_rate=60 --gpu.resolution_scale_x=2 --gpu.resolution_scale_y=2 --log.level=critical --log.flush_level=critical --gpu.xenos.readback_memexport=false --log.folder_budget=12000000 --hid.drivers=xinput "$@" > logs/session.log 2>&1
