#!/usr/bin/env python3
"""EPCOT Conky Battery Rate Widget — reads /sys/class/power_supply/BAT*."""

from __future__ import annotations

import pathlib
import sys

POWER_SUPPLY_DIR = pathlib.Path("/sys/class/power_supply")


def read_text(path: pathlib.Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def read_int(path: pathlib.Path) -> int | None:
    raw = read_text(path)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def get_battery_watts(bat: pathlib.Path) -> float | None:
    power_uw = read_int(bat / "power_now")
    if power_uw is not None:
        return abs(power_uw) / 1_000_000.0

    current_ua = read_int(bat / "current_now")
    voltage_uv = read_int(bat / "voltage_now")
    if current_ua is not None and voltage_uv is not None:
        return abs(current_ua * voltage_uv) / 1_000_000_000_000.0
    return None


def get_battery_capacity(bat: pathlib.Path) -> int | None:
    cap = read_int(bat / "capacity")
    if cap is not None:
        return max(0, min(100, cap))

    for now_name, full_name in (("energy_now", "energy_full"), ("charge_now", "charge_full")):
        now_val = read_int(bat / now_name)
        full_val = read_int(bat / full_name)
        if now_val is not None and full_val and full_val > 0:
            return max(0, min(100, int(round(now_val * 100.0 / full_val))))
    return None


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
    compact_mode = "--compact" in args
    indent = parse_int_flag(args, "--indent", 0)
    alignr = parse_int_flag(args, "--alignr", 0)
    goto = f"${{goto {indent}}}" if indent > 0 else ""
    ar = f"${{alignr {alignr}}}" if alignr > 0 else "${alignr}"

    batteries = sorted(POWER_SUPPLY_DIR.glob("BAT*")) if POWER_SUPPLY_DIR.is_dir() else []

    if not batteries:
        if compact_mode:
            print("${color4}AC POWER${color0}" if conky_mode else "AC Power")
            return 0
        msg = "AC POWER · NO BATTERY" if conky_mode else "AC Power · No Battery"
        print(f"{goto}${{font Outfit:style=Medium:size=10.5}}${{color3}}{msg}${{color0}}${{font}}" if conky_mode else msg)
        return 0

    bat = batteries[0]
    status = read_text(bat / "status") or "Unknown"
    capacity = get_battery_capacity(bat)
    watts = get_battery_watts(bat)

    cap_str = f"{capacity}%" if capacity is not None else "--%"

    if watts is None:
        rate_str = "--W"
        rate_color = "${color3}"
    elif status == "Charging":
        rate_str = f"+{watts:.1f}W"
        rate_color = "${color4}"
    elif status == "Discharging":
        rate_str = f"-{watts:.1f}W"
        if (capacity is not None and capacity <= 15) or watts >= 28.0:
            rate_color = "${color6}"
        elif watts >= 16.0:
            rate_color = "${color5}"
        else:
            rate_color = "${color2}"
    else:
        rate_str = f"{watts:.1f}W" if watts > 0.05 else "0.0W"
        rate_color = "${color3}"

    if compact_mode:
        cap_color = "${color6}" if (capacity is not None and capacity <= 15 and status == "Discharging") else "${color0}"
        if conky_mode:
            print(f"{cap_color}{cap_str} {rate_color}{rate_str}${{color0}}")
        else:
            print(f"{cap_str} {rate_str}")
        return 0

    if conky_mode:
        cap_color = "${color6}" if (capacity is not None and capacity <= 15 and status == "Discharging") else "${color0}"
        print(
            f"{goto}${{font Outfit:style=Medium:size=10.5}}{cap_color}{cap_str}${{color0}}  ${{color3}}{status.upper()}"
            f"{ar}{rate_color}{rate_str}${{color0}}${{font}}"
        )
    else:
        print(f"{cap_str}  {status}  {rate_str}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
