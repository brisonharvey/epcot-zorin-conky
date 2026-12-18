#!/usr/bin/env python3
"""EPCOT Conky Bluetooth Peripherals Battery Widget — queries UPower (with BlueZ fallback)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys

TIMEOUT = 5
MAX_DEVICES = 3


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


def clean_name(name: str, max_len: int = 16) -> str:
    name = " ".join(name.split()).strip()
    if not name:
        return "BT Device"
    return name if len(name) <= max_len else name[: max_len - 1].rstrip() + "…"


def query_upower() -> list[tuple[str, int]]:
    if not shutil.which("upower"):
        return []
    proc = subprocess.run(
        ["upower", "-e"],
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        check=False,
    )
    if proc.returncode != 0:
        return []

    devices: list[tuple[str, int]] = []
    seen_names: set[str] = set()
    for dev_path in proc.stdout.splitlines():
        dev_path = dev_path.strip()
        if not dev_path or "DisplayDevice" in dev_path or "line_power" in dev_path:
            continue
        # Skip primary laptop batteries (already handled by battery_rate.py)
        if "/battery_BAT" in dev_path:
            continue
        info = subprocess.run(
            ["upower", "-i", dev_path],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            check=False,
        )
        if info.returncode != 0:
            continue

        text = info.stdout
        if re.search(r"power supply:\s+yes", text, re.IGNORECASE):
            continue
        pct_match = re.search(r"percentage:\s+(\d+(?:\.\d+)?)%", text, re.IGNORECASE)
        if not pct_match:
            continue
        pct = int(round(float(pct_match.group(1))))

        model_match = re.search(r"model:\s+(.+)", text, re.IGNORECASE)
        vendor_match = re.search(r"vendor:\s+(.+)", text, re.IGNORECASE)
        raw_name = (
            model_match.group(1).strip()
            if model_match
            else (vendor_match.group(1).strip() if vendor_match else dev_path.rsplit("/", 1)[-1])
        )
        label = clean_name(raw_name)
        key = label.lower()
        if key not in seen_names:
            seen_names.add(key)
            devices.append((label, pct))
    return devices


def query_bluez() -> list[tuple[str, int]]:
    if not shutil.which("gdbus"):
        return []
    proc = subprocess.run(
        [
            "gdbus",
            "call",
            "--system",
            "--dest",
            "org.bluez",
            "--object-path",
            "/",
            "--method",
            "org.freedesktop.DBus.ObjectManager.GetManagedObjects",
        ],
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        return []

    devices: list[tuple[str, int]] = []
    # Split roughly by managed device object paths
    chunks = re.split(r"(?='/org/bluez/hci\d+/dev_[0-9A-F_]+')", proc.stdout)
    for chunk in chunks:
        if not chunk.startswith("'/org/bluez/hci"):
            continue
        if "'org.bluez.Battery1'" not in chunk:
            continue
        if "'Connected': <true>" not in chunk:
            continue
        pct_match = re.search(r"'Percentage':\s*<byte\s+(0x[0-9a-fA-F]+|\d+)>", chunk)
        if not pct_match:
            continue
        pct_val = int(pct_match.group(1), 0)
        name_match = re.search(r"'Alias':\s*<'([^']+)'>", chunk) or re.search(
            r"'Name':\s*<'([^']+)'>", chunk
        )
        raw_name = name_match.group(1) if name_match else "Bluetooth"
        devices.append((clean_name(raw_name), pct_val))
    return devices


def pct_color(pct: int) -> str:
    if pct <= 20:
        return "${color6}"
    if pct <= 45:
        return "${color5}"
    if pct >= 80:
        return "${color4}"
    return "${color2}"


def main() -> int:
    args = sys.argv[1:]
    conky_mode = "--conky" in args
    alignr = parse_int_flag(args, "--alignr", 0)
    ar = f"${{alignr {alignr}}}" if alignr > 0 else "${alignr}"

    try:
        devices = query_upower()
        if not devices:
            devices = query_bluez()
    except (subprocess.TimeoutExpired, OSError):
        devices = []

    if not devices:
        if conky_mode:
            print(f"{ar}${{font Outfit:style=Regular:size=10}}${{color3}}BT  ·  NO DEVICES${{color0}}${{font}}")
        else:
            print("BT · No devices")
        return 0

    shown = devices[:MAX_DEVICES]
    if conky_mode:
        parts = [f"${{color3}}{name} {pct_color(pct)}{pct}%" for name, pct in shown]
        joined = "  ${color3}·  ".join(parts)
        print(f"{ar}${{font Outfit:style=Medium:size=10}}{joined}${{color0}}${{font}}")
    else:
        print("  ·  ".join(f"{name} {pct}%" for name, pct in shown))
    return 0


if __name__ == "__main__":
    sys.exit(main())
