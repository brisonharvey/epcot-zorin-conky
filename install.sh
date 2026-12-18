#!/usr/bin/env bash
# Installer for the EPCOT Spaceship Earth Illuminated Glass Conky Suite (Zorin OS / GNOME).
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${HOME}/.config/conky"
AUTOSTART_DIR="${HOME}/.config/autostart"
AUTOSTART_FILE="${AUTOSTART_DIR}/conky-epcot.desktop"

APPLY_DOCK=0
APPLY_ICONS=0
START_NOW=1

for arg in "$@"; do
  case "${arg}" in
    --dock) APPLY_DOCK=1 ;;
    --icons) APPLY_ICONS=1 ;;
    --all) APPLY_DOCK=1; APPLY_ICONS=1 ;;
    --no-start) START_NOW=0 ;;
    -h|--help)
      echo "Usage: ./install.sh [--dock] [--icons] [--all] [--no-start]"
      echo "  --dock      Apply Zorin Taskbar floating dock opacity (0.72) & Beacon pink border"
      echo "  --icons     Install & activate the Colloid-Purple-Dark icon theme"
      echo "  --all       Apply both --dock and --icons"
      echo "  --no-start  Install files without launching Conky immediately"
      exit 0
      ;;
  esac
done

echo "==> Checking prerequisites..."
missing=()
for bin in conky python3 curl unzip fc-list; do
  command -v "${bin}" >/dev/null 2>&1 || missing+=("${bin}")
done
if [ "${#missing[@]}" -gt 0 ]; then
  echo "Missing required tools: ${missing[*]}" >&2
  echo "Install them on Zorin OS / Ubuntu with:" >&2
  echo "  sudo apt update && sudo apt install -y conky-all python3 playerctl upower curl unzip fontconfig" >&2
  exit 1
fi

if ! conky -v 2>/dev/null | grep -qi "Cairo"; then
  echo "Warning: Your installed Conky binary does not list Cairo Lua bindings." >&2
  echo "Install 'conky-all' for sculpted frosted glass panels and circular gauges." >&2
fi

if ! command -v playerctl >/dev/null 2>&1; then
  echo "Note: 'playerctl' is not installed (optional, recommended for fastest Spotify updates)."
  echo "      Install anytime with: sudo apt install -y playerctl"
fi

echo "==> Installing Conky suite into ${TARGET_DIR}..."
mkdir -p "${TARGET_DIR}/scripts"

# Preserve user's existing .env if already configured
if [ -f "${TARGET_DIR}/.env" ]; then
  cp "${TARGET_DIR}/.env" "/tmp/epcot_conky_env_backup_$$"
fi

cp "${REPO_DIR}/conky/conky_left.conf" \
   "${REPO_DIR}/conky/conky_center.conf" \
   "${REPO_DIR}/conky/conky_right.conf" \
   "${REPO_DIR}/conky/epcot_glass.lua" \
   "${REPO_DIR}/conky/start.sh" \
   "${REPO_DIR}/conky/.env.example" \
   "${TARGET_DIR}/"

cp "${REPO_DIR}/conky/scripts/"*.py \
   "${REPO_DIR}/conky/scripts/install_fonts.sh" \
   "${TARGET_DIR}/scripts/"

if [ -f "/tmp/epcot_conky_env_backup_$$" ]; then
  mv "/tmp/epcot_conky_env_backup_$$" "${TARGET_DIR}/.env"
elif [ ! -f "${TARGET_DIR}/.env" ]; then
  cp "${TARGET_DIR}/.env.example" "${TARGET_DIR}/.env"
fi

chmod +x "${TARGET_DIR}/start.sh" "${TARGET_DIR}/scripts/"*.py "${TARGET_DIR}/scripts/install_fonts.sh"

echo "==> Checking & installing required fonts (Montserrat, Outfit, Prototype)..."
"${TARGET_DIR}/scripts/install_fonts.sh"

echo "==> Creating GNOME autostart entry at ${AUTOSTART_FILE}..."
mkdir -p "${AUTOSTART_DIR}"
cat > "${AUTOSTART_FILE}" <<EOF
[Desktop Entry]
Type=Application
Name=EPCOT Spaceship Earth Conky Suite
Comment=Three-panel EPCOT illuminated glass desktop widgets
Exec=${TARGET_DIR}/start.sh
Terminal=false
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=5
EOF

if [ "${APPLY_DOCK}" = "1" ]; then
  echo "==> Applying Zorin Taskbar floating dock opacity & Beacon border..."
  "${REPO_DIR}/gnome/apply-dock-theme.sh"
fi

if [ "${APPLY_ICONS}" = "1" ]; then
  echo "==> Installing & activating Colloid-Purple-Dark icon pack..."
  "${REPO_DIR}/gnome/install-icons.sh"
fi

if [ "${START_NOW}" = "1" ]; then
  echo "==> Starting EPCOT Conky suite..."
  "${TARGET_DIR}/start.sh"
fi

echo ""
echo "Installation complete!"
echo "  1. Edit ${TARGET_DIR}/.env to set your WEATHER_LOCATION, WEATHER_CITY_LABEL, and TODOIST_API_TOKEN."
echo "  2. Edit ${TARGET_DIR}/scripts/sports.py to customize your favorite teams."
echo "  3. Restart anytime with: ${TARGET_DIR}/start.sh"
