#!/usr/bin/env bash
# Optional portable helper to install Montserrat and Outfit Google Fonts if missing.
set -euo pipefail

FONT_DIR="${HOME}/.local/share/fonts/epcot-conky"
mkdir -p "${FONT_DIR}"

INSTALLED_FONTS="$(fc-list : family 2>/dev/null || true)"

check_font() {
  grep -qi "${1}" <<<"${INSTALLED_FONTS}"
}

download_font() {
  local name="$1"
  local url="$2"
  local dest="$3"
  echo "Downloading ${name}..."
  curl -fsSL "${url}" -o "${dest}"
}

if ! check_font "Montserrat"; then
  download_font "Montserrat SemiBold" \
    "https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-SemiBold.ttf" \
    "${FONT_DIR}/Montserrat-SemiBold.ttf"
  download_font "Montserrat Regular" \
    "https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-Regular.ttf" \
    "${FONT_DIR}/Montserrat-Regular.ttf"
else
  echo "Montserrat is already installed."
fi

if ! check_font "Outfit"; then
  download_font "Outfit Regular" \
    "https://github.com/Outfitio/Outfit-Fonts/raw/main/fonts/ttf/Outfit-Regular.ttf" \
    "${FONT_DIR}/Outfit-Regular.ttf"
  download_font "Outfit Medium" \
    "https://github.com/Outfitio/Outfit-Fonts/raw/main/fonts/ttf/Outfit-Medium.ttf" \
    "${FONT_DIR}/Outfit-Medium.ttf"
  download_font "Outfit SemiBold" \
    "https://github.com/Outfitio/Outfit-Fonts/raw/main/fonts/ttf/Outfit-SemiBold.ttf" \
    "${FONT_DIR}/Outfit-SemiBold.ttf"
else
  echo "Outfit is already installed."
fi

if ! check_font "Prototype"; then
  echo "Downloading EPCOT Prototype font..."
  curl -fsSL -L -A "Mozilla/5.0" "https://www.1001fonts.com/download/prototype.zip" -o /tmp/prototype.zip
  unzip -o -q /tmp/prototype.zip "*.ttf" -d "${FONT_DIR}"
  rm -f /tmp/prototype.zip
else
  echo "Prototype is already installed."
fi

fc-cache -f "${FONT_DIR}"
echo "Font check complete."
