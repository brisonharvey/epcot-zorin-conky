#!/usr/bin/env python3
"""EPCOT Conky Weather Widget — fetches current weather from wttr.in.

Auto-detects the current location by IP when WEATHER_LOCATION is unset or "auto",
or queries an explicit city when WEATHER_LOCATION is set in ~/.config/conky/.env.
"""

from __future__ import annotations

import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

ENV_PATH = pathlib.Path.home() / ".config" / "conky" / ".env"
TIMEOUT = 5

US_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR",
    "california": "CA", "colorado": "CO", "connecticut": "CT", "delaware": "DE",
    "district of columbia": "DC", "florida": "FL", "georgia": "GA", "hawaii": "HI",
    "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS",
    "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC",
    "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT",
    "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY",
}

# Monochrome BMP symbols (DejaVu Sans safe, matches EPCOT etched-glass aesthetic)
WWO_ICONS = {
    "113": "☀",  # Sunny / Clear
    "116": "☁",  # Partly cloudy
    "119": "☁",  # Cloudy
    "122": "☁",  # Overcast
    "143": "≡",  # Mist
    "176": "☂",  # Patchy rain
    "179": "❄",  # Patchy snow
    "182": "☂",  # Patchy sleet
    "185": "☂",  # Patchy freezing drizzle
    "200": "⚡", # Thundery outbreaks
    "227": "❄",  # Blowing snow
    "230": "❄",  # Blizzard
    "248": "≡",  # Fog
    "260": "≡",  # Freezing fog
    "263": "☂",  # Patchy light drizzle
    "266": "☂",  # Light drizzle
    "281": "☂",  # Freezing drizzle
    "284": "☂",  # Heavy freezing drizzle
    "293": "☂",  # Patchy light rain
    "296": "☂",  # Light rain
    "299": "☂",  # Moderate rain at times
    "302": "☂",  # Moderate rain
    "305": "☂",  # Heavy rain at times
    "308": "☂",  # Heavy rain
    "311": "☂",  # Light freezing rain
    "314": "☂",  # Moderate or heavy freezing rain
    "317": "☂",  # Light sleet
    "320": "☂",  # Moderate or heavy sleet
    "323": "❄",  # Patchy light snow
    "326": "❄",  # Light snow
    "329": "❄",  # Patchy moderate snow
    "332": "❄",  # Moderate snow
    "335": "❄",  # Patchy heavy snow
    "338": "❄",  # Heavy snow
    "350": "❄",  # Ice pellets
    "353": "☂",  # Light rain shower
    "356": "☂",  # Moderate or heavy rain shower
    "359": "☂",  # Torrential rain shower
    "362": "☂",  # Light sleet showers
    "365": "☂",  # Moderate or heavy sleet showers
    "368": "❄",  # Light snow showers
    "371": "❄",  # Moderate or heavy snow showers
    "374": "❄",  # Light showers of ice pellets
    "377": "❄",  # Moderate or heavy showers of ice pellets
    "386": "⚡", # Patchy light rain with thunder
    "389": "⚡", # Moderate or heavy rain with thunder
    "392": "⚡", # Patchy light snow with thunder
    "395": "⚡", # Moderate or heavy snow with thunder
}


def load_env_var(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    if ENV_PATH.is_file():
        try:
            for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[len("export ") :].strip()
                key, value = line.split("=", 1)
                if key.strip() == name:
                    cleaned = value.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
        except OSError:
            pass
    return ""


def truncate(text: str, max_len: int) -> str:
    text = text.strip()
    return text if len(text) <= max_len else text[: max_len - 1].rstrip() + "…"


def fetch_weather(location: str) -> dict:
    # Empty location or "auto" tells wttr.in to auto-detect current location by IP
    if not location or location.lower() == "auto":
        url = "https://wttr.in/?format=j1"
    else:
        url = f"https://wttr.in/{urllib.parse.quote(location)}?format=j1"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "curl/8.5.0",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def format_city_label(data: dict, explicit_label: str, fallback_loc: str) -> str:
    if explicit_label:
        return truncate(explicit_label.upper(), 22)
    area = (data.get("nearest_area") or [{}])[0]
    city = str(((area.get("areaName") or [{}])[0]).get("value") or "").strip()
    region = str(((area.get("region") or [{}])[0]).get("value") or "").strip()
    country = str(((area.get("country") or [{}])[0]).get("value") or "").strip()

    if city:
        state_abbr = US_STATES.get(region.lower())
        if state_abbr:
            return truncate(f"{city}, {state_abbr}".upper(), 22)
        if region and region.lower() != city.lower():
            return truncate(f"{city}, {region}".upper(), 22)
        if country:
            short_country = "UK" if country.lower() == "united kingdom" else country
            return truncate(f"{city}, {short_country}".upper(), 22)
        return truncate(city.upper(), 22)

    if fallback_loc and fallback_loc.lower() != "auto":
        return truncate(fallback_loc.replace("+", " ").upper(), 22)
    return "LOCAL WEATHER"


def parse_int_flag(args: list[str], flag: str, default: int = 0) -> int:
    for idx, arg in enumerate(args):
        if arg == flag and idx + 1 < len(args):
            try:
                return int(args[idx + 1])
            except ValueError:
                return default
        if arg.startswith(f"{flag}="):
            try:
                return int(arg.split("=", 1)[1])
            except ValueError:
                return default
    return default


def main() -> int:
    args = sys.argv[1:]
    conky_mode = "--conky" in args
    masthead_mode = "--masthead" in args
    indent = parse_int_flag(args, "--indent", 0)
    goto = f"${{goto {indent}}}" if indent > 0 else ""

    location = load_env_var("WEATHER_LOCATION")
    explicit_label = load_env_var("WEATHER_CITY_LABEL")

    try:
        data = fetch_weather(location)
        cur = (data.get("current_condition") or [{}])[0]
        temp_f = cur.get("temp_F", "--")
        feels_f = cur.get("FeelsLikeF", "--")
        wind_mph = cur.get("windspeedMiles", "--")
        wind_dir = cur.get("winddir16Point", "")
        code = str(cur.get("weatherCode", ""))
        desc_list = cur.get("weatherDesc") or [{}]
        desc = truncate(str(desc_list[0].get("value", "Unknown")), 20)
        icon = WWO_ICONS.get(code, "◆")
        wind_str = f"{wind_mph} mph {wind_dir}".strip()
        city_label = format_city_label(data, explicit_label, location)

        if conky_mode:
            if masthead_mode:
                print(
                    f"{goto}${{font Prototype:size=14}}${{color0}}EPCOT CENTER${{font}}  "
                    f"${{color3}}${{font Outfit:style=Medium:size=9.5}}·  {city_label}${{font}}"
                )
                vpad = "${voffset 5}"
            else:
                vpad = ""
            print(
                f"{vpad}{goto}${{color2}}${{font DejaVu Sans:size=14}}${{voffset 1}}{icon}${{voffset -1}}${{font}}${{color0}}  "
                f"${{font Outfit:style=SemiBold:size=18}}{temp_f}°F${{font}}  "
                f"${{font Outfit:style=Regular:size=11.5}}${{color0}}{desc}${{font}}"
            )
            print(
                f"{goto}${{voffset 2}}${{font Outfit:style=Regular:size=10.5}}${{color3}}Feels ${{color0}}{feels_f}°F"
                f"  ${{color3}}·  Wind ${{color0}}{wind_str}${{color0}}${{font}}"
            )
        else:
            print(f"{icon} {temp_f}°F  {desc}  ({city_label})")
            print(f"Feels {feels_f}°F  ·  Wind {wind_str}")
        return 0
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError, OSError):
        fallback_label = (explicit_label or "LOCAL WEATHER").upper()
        if conky_mode:
            if masthead_mode:
                print(
                    f"{goto}${{font Prototype:size=14}}${{color0}}EPCOT CENTER${{font}}  "
                    f"${{color3}}${{font Outfit:style=Medium:size=9.5}}·  {fallback_label}${{font}}"
                )
                print(f"${{voffset 5}}{goto}${{color3}}Weather offline${{color0}}")
                print("${voffset 2}")
            else:
                print(f"{goto}${{color3}}Weather offline${{color0}}\n")
        else:
            print("Weather offline")
        return 0


if __name__ == "__main__":
    sys.exit(main())
