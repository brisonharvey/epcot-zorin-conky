# EPCOT Spaceship Earth — Illuminated Glass Conky & Zorin OS Suite

A modular, three-panel **Conky + Cairo Lua** desktop widget suite for **Zorin OS (GNOME)** styled after modern **EPCOT Center / World Celebration** illuminated glass wayfinding signage and sculpted to hug a dark **Spaceship Earth ("Beacon of Magic")** wallpaper.

<!-- Drop a screenshot named screenshot.png in the repo root before pushing! -->
<!-- ![EPCOT Spaceship Earth Zorin OS Desktop](screenshot.png) -->

---

## Highlights

- **Sculpted Concave Glass Wings (`epcot_glass.lua`)** — Left and right frosted smoked-glass wings curve along the exact circular silhouette of Spaceship Earth, outlined with a glowing **cyan → violet → warm Beacon pink/rose** light-pipe, subtle geodesic triangular lattice, and 4-point starlight glints.
- **Floating EPCOT Center Crown Clock (`conky_center.conf`)** — Displays live time and date in the iconic **`Prototype`** EPCOT signage typeface above a luminous crown arc uniting both side wings.
- **Custom Vector Emblems & Telemetry Rings** — Classic 5-ring **EPCOT Center** emblem on the left, **World Celebration** triangulated Spaceship Earth medallion on the right, and glowing circular **CPU & RAM** arc gauges.
- **Standalone Python 3 Widgets (stdlib only, zero `pip` installs)**:
  - **Weather** (`weather.py`) — Auto-detects your current location (with optional manual city override in `.env`) and shows live conditions, temperature, feels-like, and wind via `wttr.in`.
  - **Todoist Today** (`todoist.py`) — Up to 5 today/overdue tasks via Todoist Unified API v1.
  - **Multi-League Scoreboard** (`sports.py`) — Live, upcoming, and recent scores via ESPN public JSON endpoints (CFB, MBB, NBA, NFL, MLB — easily customizable).
  - **Disney World Wait Times** (`disney_waits.py`) — Live standby waits & `DOWN`/`CLOSED`/`REFURB` status via ThemeParks.wiki v1 (no API key required, auto-caches attraction UUIDs).
  - **Spotify Now Playing** (`spotify.py`) — Persistent background MPRIS watcher daemon (`playerctl` with `gdbus` fallback) updating a tmpfs cache for smooth 1-second progress ticking with minimal CPU usage.
  - **Power & Bluetooth Peripherals** (`battery_rate.py`, `bt_battery.py`) — Live laptop charge/discharge wattage (`+W`/`-W`) or AC status plus wireless/Bluetooth peripheral battery percentages via UPower/BlueZ.
- **Automatic Multi-Monitor Mirroring** — `start.sh` detects active displays via `xrandr` and mirrors the 3-panel layout onto every connected monitor via `xinerama_head`.

---

## Desktop Environment & Theme Stack

| Component | Setting |
| :--- | :--- |
| **OS** | Zorin OS 18.2 (GNOME / Wayland + XWayland) |
| **GTK & Shell Theme** | `ZorinBlue-Dark` |
| **Icon Theme** | [`Colloid-Purple-Dark`](https://github.com/vinceliuice/Colloid-icon-theme) |
| **Fonts** | `Prototype` (EPCOT signage), `Montserrat` SemiBold (headers), `Outfit` (body & telemetry) |
| **Wallpaper** | Spaceship Earth "Beacon of Magic" (6008×4006, GNOME `picture-options='zoom'` on `1920×1080`) |

---

## Prerequisites

Install the required packages on Zorin OS / Ubuntu:

```bash
sudo apt update
sudo apt install -y conky-all python3 playerctl upower curl unzip fontconfig
```

> **Note:** `conky-all` is required for **Lua + Cairo** support (`epcot_glass.lua`).

---

## Quick Install

```bash
git clone https://github.com/brisonharvey/epcot-zorin-conky.git
cd epcot-zorin-conky
chmod +x install.sh gnome/apply-dock-theme.sh gnome/install-icons.sh
./install.sh --all
```

What `./install.sh` does:
1. Copies the Conky configs, Lua glass renderer, and Python scripts into `~/.config/conky/`.
2. Installs `Montserrat`, `Outfit`, and `Prototype` fonts into `~/.local/share/fonts/epcot-conky/` if missing.
3. Creates a GNOME autostart entry at `~/.config/autostart/conky-epcot.desktop` (with a 5-second login delay).
4. *(With `--dock` or `--all`)* Applies the floating Zorin Taskbar dock opacity (`0.72`) and subtle `1px` Beacon pink etched border so dock icons pop cleanly against the illuminated lower triangles.
5. *(With `--icons` or `--all`)* Downloads and activates the **`Colloid-Purple-Dark`** icon pack via `gnome/install-icons.sh`.
6. Launches the background Spotify watcher and all three panels across your monitors.

---

## Customization

### 1. Todoist Token & Optional Weather Override (`~/.config/conky/.env`)
Weather **auto-detects your current location** out of the box (including the city label beside `EPCOT CENTER`). To enable Todoist or pin a specific city, edit `~/.config/conky/.env`:

```env
TODOIST_API_TOKEN=your_personal_token_here
# Leave as "auto" (or blank) for automatic current location:
WEATHER_LOCATION=auto
WEATHER_CITY_LABEL=
```

Then restart: `~/.config/conky/start.sh`

### 2. Favorite Sports Teams (`~/.config/conky/scripts/sports.py`)
Edit the `TEAMS` list at the top of `scripts/sports.py`:

```python
# (league_tag, team_abbr, espn_team_id, espn_sport_path)
TEAMS = [
    ("CFB", "WVU", "277", "football/college-football"),
    ("MBB", "WVU", "277", "basketball/mens-college-basketball"),
    ("NBA", "BOS", "2", "basketball/nba"),
    ("NFL", "DAL", "6", "football/nfl"),
    ("MLB", "NYY", "10", "baseball/mlb"),
]
```

### 3. Disney World Attractions (`~/.config/conky/scripts/disney_waits.py`)
Edit `TARGETS` in `scripts/disney_waits.py` and delete `~/.config/conky/scripts/disney_ids.json` — the script will automatically resolve and cache the new ThemeParks.wiki entity UUIDs on its next run.

### 4. Wallpaper / Screen Resolution Calibration (`~/.config/conky/epcot_glass.lua`)
The concave arcs are tuned for a `1920×1080` display (`zoom` wallpaper crop). If you use a `1440p` or `4K` monitor or a different circular wallpaper, adjust the constants near the top of `epcot_glass.lua`:

```lua
local SCREEN_W = 1920.0
local GAP_X = 24.0
local GAP_Y = 48.0
local SPHERE_CX = 971.0
local SPHERE_CY = 930.0
local ARC_R = 738.0
```

---

## GNOME Shell Extensions

See [gnome/extensions.txt](gnome/extensions.txt) for the complete list of extension UUIDs. Core visual extensions used in this setup:

- **Zorin Taskbar** *(built-in)* — Floating bottom dock (`./gnome/apply-dock-theme.sh` applies `0.72` opacity + `1px` rose-pink border; run with `--reset` to revert).
- **Blur my Shell** (`blur-my-shell@aunetx`)
- **Just Perfection** (`just-perfection-desktop@just-perfection`)
- **Dynamic Music Pill** (`dynamic-music-pill@andbal`)
- **Lilypad** (`lilypad@shendrew.github.io`)
- **System Monitor** (`system-monitor@gnome-shell-extensions.gcampax.github.com`)
- **User Themes** (`user-theme@gnome-shell-extensions.gcampax.github.com`)
- **Zorin Tiling Shell**, **Zorin Magic Lamp**, **Zorin Window Move Effect** *(built-in)*

---

## Troubleshooting

- **Spotify shows "Spotify not running" while playing (Snap package):** Make sure `~/.config/conky/start.sh` is started from a normal terminal or GNOME login autostart (`unconfined` AppArmor context) so `playerctl` / `gdbus` can query the Spotify Snap's MPRIS D-Bus interface.
- **Check logs:** Inspect `~/.config/conky/conky.log` or test any widget script directly in the terminal (`~/.config/conky/scripts/disney_waits.py`).
- **Fonts:** Re-run `~/.config/conky/scripts/install_fonts.sh` and `fc-cache -f`.

---

## License

MIT — see [LICENSE](LICENSE). The **Prototype** font is created by Justin Callaghan and is free for personal use (downloaded directly by `install_fonts.sh`, not bundled in this repository).
