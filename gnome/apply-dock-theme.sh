#!/usr/bin/env bash
# Applies (or resets) the floating Zorin Taskbar dock opacity & subtle Beacon of Magic border
# so dock icons pop cleanly against the illuminated lower triangles of Spaceship Earth.
set -euo pipefail

SCHEMA="org.gnome.shell.extensions.zorin-taskbar"

if ! command -v gsettings >/dev/null 2>&1; then
  echo "Error: gsettings not found." >&2
  exit 1
fi

if ! gsettings list-schemas | grep -qx "${SCHEMA}"; then
  echo "Notice: ${SCHEMA} schema not found (this script targets Zorin OS Taskbar)." >&2
  exit 0
fi

if [ "${1:-}" = "--reset" ]; then
  gsettings reset "${SCHEMA}" trans-use-custom-opacity
  gsettings reset "${SCHEMA}" trans-panel-opacity
  gsettings reset "${SCHEMA}" trans-use-border
  gsettings reset "${SCHEMA}" trans-border-use-custom-color
  gsettings reset "${SCHEMA}" trans-border-custom-color
  gsettings reset "${SCHEMA}" trans-border-width
  echo "Zorin Taskbar dock opacity & border reset to defaults."
  exit 0
fi

gsettings set "${SCHEMA}" panel-position 'BOTTOM'
gsettings set "${SCHEMA}" panel-margin 12
gsettings set "${SCHEMA}" intellihide true
gsettings set "${SCHEMA}" trans-use-custom-opacity true
gsettings set "${SCHEMA}" trans-panel-opacity 0.72
gsettings set "${SCHEMA}" trans-use-border true
gsettings set "${SCHEMA}" trans-border-use-custom-color true
gsettings set "${SCHEMA}" trans-border-custom-color 'rgba(244,114,182,0.28)'
gsettings set "${SCHEMA}" trans-border-width 1

echo "Applied Zorin Taskbar floating dock opacity (0.72) and Beacon pink 1px border."
echo "Run with --reset to restore Zorin defaults."
