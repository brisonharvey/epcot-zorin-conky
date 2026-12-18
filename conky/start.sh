#!/usr/bin/env bash
# Launcher for the EPCOT Spaceship Earth Illuminated Glass Conky Widget Suite.
set -euo pipefail

CONKY_DIR="${HOME}/.config/conky"
LEFT_CONF="${CONKY_DIR}/conky_left.conf"
CENTER_CONF="${CONKY_DIR}/conky_center.conf"
RIGHT_CONF="${CONKY_DIR}/conky_right.conf"
ENV_FILE="${CONKY_DIR}/.env"
LOG_FILE="${CONKY_DIR}/conky.log"
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
SPOTIFY_CACHE="${RUNTIME_DIR}/epcot_spotify.conky"
SPOTIFY_PID="${RUNTIME_DIR}/epcot_spotify.pid"

# 1. Stop any running conky instances and previous Spotify watcher cleanly
if [ -f "${SPOTIFY_PID}" ]; then
  old_pid="$(cat "${SPOTIFY_PID}" 2>/dev/null || true)"
  if [ -n "${old_pid}" ] && kill -0 "${old_pid}" 2>/dev/null; then
    kill "${old_pid}" 2>/dev/null || true
  fi
  rm -f "${SPOTIFY_PID}"
fi
pkill -f "${CONKY_DIR}/scripts/spotify.py.*--daemon" 2>/dev/null || true

if pgrep -x conky >/dev/null 2>&1; then
  pkill -x conky || true
  for _ in 1 2 3 4 5; do
    pgrep -x conky >/dev/null 2>&1 || break
    sleep 0.2
  done
  pkill -9 -x conky >/dev/null 2>&1 || true
fi

# 2. Check required fonts (Montserrat, Outfit, Prototype)
if command -v fc-list >/dev/null 2>&1; then
  installed_fonts="$(fc-list : family 2>/dev/null || true)"
  missing_fonts=()
  grep -qi "Montserrat" <<<"${installed_fonts}" || missing_fonts+=("Montserrat")
  grep -qi "Outfit" <<<"${installed_fonts}" || missing_fonts+=("Outfit")
  grep -qi "Prototype" <<<"${installed_fonts}" || missing_fonts+=("Prototype")
  if [ "${#missing_fonts[@]}" -gt 0 ]; then
    echo "[conky-epcot] Warning: Missing font(s): ${missing_fonts[*]}" >&2
    echo "[conky-epcot] Run ${CONKY_DIR}/scripts/install_fonts.sh to install them." >&2
  fi
fi

# 3. Load optional ~/.config/conky/.env (e.g. TODOIST_API_TOKEN)
if [ -f "${ENV_FILE}" ]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

# 4. Detect display server ($XDG_SESSION_TYPE) and Conky Wayland capability
SESSION_TYPE="${XDG_SESSION_TYPE:-x11}"
if [ "${SESSION_TYPE}" = "wayland" ] && conky -v 2>/dev/null | grep -qi "Wayland:"; then
  export CONKY_USE_WAYLAND=1
else
  export CONKY_USE_WAYLAND=0
  # Ensure DISPLAY is populated for XWayland / Xorg autostart
  if [ -z "${DISPLAY:-}" ]; then
    for sock in /tmp/.X11-unix/X*; do
      if [ -S "${sock}" ]; then
        export DISPLAY=":${sock##*/X}"
        break
      fi
    done
    export DISPLAY="${DISPLAY:-:0}"
  fi
fi

# 5. Detect connected monitor count for multi-monitor mirroring
MONITOR_COUNT=1
if [ "${CONKY_USE_WAYLAND}" = "0" ] && command -v xrandr >/dev/null 2>&1; then
  detected="$(xrandr --listactivemonitors 2>/dev/null | awk 'NR==1 && $1 == "Monitors:" { print $2 }' || true)"
  if [[ "${detected}" =~ ^[1-9][0-9]*$ ]]; then
    MONITOR_COUNT="${detected}"
  else
    detected="$(xrandr --query 2>/dev/null | grep -c ' connected' || true)"
    if [[ "${detected}" =~ ^[1-9][0-9]*$ ]]; then
      MONITOR_COUNT="${detected}"
    fi
  fi
fi

# 6. Start background Spotify MPRIS watcher + flanking glass panels on every monitor
: > "${LOG_FILE}"
nohup "${CONKY_DIR}/scripts/spotify.py" --daemon --conky \
  --indent 238 --alignr 22 \
  --out "${SPOTIFY_CACHE}" --pidfile "${SPOTIFY_PID}" \
  >>"${LOG_FILE}" 2>&1 </dev/null &
for _ in 1 2 3 4 5; do
  [ -s "${SPOTIFY_CACHE}" ] && break
  sleep 0.15
done

for ((head = 0; head < MONITOR_COUNT; head++)); do
  CONKY_HEAD="${head}" nohup conky -d -c "${LEFT_CONF}" >>"${LOG_FILE}" 2>&1 </dev/null &
  sleep 0.2
  CONKY_HEAD="${head}" nohup conky -d -c "${CENTER_CONF}" >>"${LOG_FILE}" 2>&1 </dev/null &
  sleep 0.2
  CONKY_HEAD="${head}" nohup conky -d -c "${RIGHT_CONF}" >>"${LOG_FILE}" 2>&1 </dev/null &
  sleep 0.2
done
sleep 0.3

echo "EPCOT Conky suite started (session=${SESSION_TYPE}, wayland_native=${CONKY_USE_WAYLAND}, DISPLAY=${DISPLAY:-unset}, monitors=${MONITOR_COUNT}, spotify_watcher=on)."
