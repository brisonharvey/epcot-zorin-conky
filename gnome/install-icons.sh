#!/usr/bin/env bash
# Installs (if missing) and activates the Colloid-Purple-Dark icon theme
# from https://github.com/vinceliuice/Colloid-icon-theme to match the Spaceship Earth palette.
set -euo pipefail

ICON_THEME="Colloid-Purple-Dark"
ICON_DIR="${HOME}/.local/share/icons"

if [ "${1:-}" = "--reset" ]; then
  if command -v gsettings >/dev/null 2>&1; then
    gsettings reset org.gnome.desktop.interface icon-theme
    echo "Icon theme reset to system default."
  fi
  exit 0
fi

if [ ! -d "${ICON_DIR}/${ICON_THEME}" ] && [ ! -d "${HOME}/.icons/${ICON_THEME}" ] && [ ! -d "/usr/share/icons/${ICON_THEME}" ]; then
  if ! command -v git >/dev/null 2>&1; then
    echo "Error: 'git' is required to download Colloid-icon-theme." >&2
    echo "Install it with: sudo apt install -y git" >&2
    exit 1
  fi
  tmp_dir="$(mktemp -d)"
  trap 'rm -rf "${tmp_dir}"' EXIT
  echo "==> Downloading Colloid-icon-theme (purple variant)..."
  git clone --depth 1 https://github.com/vinceliuice/Colloid-icon-theme.git "${tmp_dir}/Colloid-icon-theme"
  mkdir -p "${ICON_DIR}"
  "${tmp_dir}/Colloid-icon-theme/install.sh" -t purple -d "${ICON_DIR}"
else
  echo "${ICON_THEME} is already installed."
fi

if command -v gsettings >/dev/null 2>&1; then
  gsettings set org.gnome.desktop.interface icon-theme "${ICON_THEME}"
  echo "Activated icon theme: ${ICON_THEME}"
else
  echo "Installed ${ICON_THEME} into ${ICON_DIR}. Select it in Zorin Appearance / GNOME Tweaks."
fi
