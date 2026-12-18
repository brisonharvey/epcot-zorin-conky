#!/usr/bin/env python3
"""EPCOT Conky Spotify Widget — MPRIS via playerctl with gdbus fallback.

Supports both one-shot CLI usage and persistent background `--daemon` mode
that atomically updates a tmpfs file for zero-overhead Conky `${catp}` reads.
"""

from __future__ import annotations

import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time

TIMEOUT = 5
BAR_WIDTH = 18


def default_runtime_dir() -> pathlib.Path:
    xdg = os.environ.get("XDG_RUNTIME_DIR")
    if xdg and os.path.isdir(xdg):
        return pathlib.Path(xdg)
    return pathlib.Path("/tmp")


def truncate(text: str, max_len: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= max_len else text[: max_len - 1].rstrip() + "…"


def fmt_time(seconds: float) -> str:
    secs = max(0, int(seconds))
    mins, rem = divmod(secs, 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours}:{mins:02d}:{rem:02d}"
    return f"{mins}:{rem:02d}"


def build_progress_bar_parts(pos_s: float, dur_s: float, width: int = BAR_WIDTH) -> tuple[str, str]:
    if dur_s <= 0:
        return "", "─" * width
    ratio = max(0.0, min(1.0, pos_s / dur_s))
    idx = min(width - 1, int(round(ratio * (width - 1))))
    return "━" * idx + "●", "─" * (width - 1 - idx)


def query_via_playerctl() -> dict | None:
    fmt = "{{status}}\t{{title}}\t{{artist}}\t{{position}}\t{{mpris:length}}"
    proc = subprocess.run(
        ["playerctl", "-p", "spotify", "metadata", "--format", fmt],
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.rstrip("\r\n"):
        return None
    parts = proc.stdout.rstrip("\r\n").split("\t")
    if len(parts) < 3:
        return None
    status = parts[0].strip()
    title = parts[1].strip()
    artist = parts[2].strip()
    try:
        pos_us = float(parts[3]) if len(parts) > 3 and parts[3] else 0.0
    except ValueError:
        pos_us = 0.0
    try:
        dur_us = float(parts[4]) if len(parts) > 4 and parts[4] else 0.0
    except ValueError:
        dur_us = 0.0
    return {
        "status": status,
        "title": title,
        "artist": artist,
        "pos_s": pos_us / 1_000_000.0,
        "dur_s": dur_us / 1_000_000.0,
    }


def _extract_gvariant_str(blob: str, key: str) -> str:
    # Handle both scalar strings (<'val'>) and GVariant string arrays (<['a', 'b']> or <@as ['a']>)
    arr_pat = rf"'{re.escape(key)}':\s*<(?:@as\s+)?\[([^\]]*)\]>"
    arr_match = re.search(arr_pat, blob)
    if arr_match:
        items = re.findall(r"'((?:[^'\\]|\\.)*)'", arr_match.group(1))
        if items:
            return ", ".join(s.replace("\\'", "'").replace("\\\\", "\\") for s in items)
        return ""
    scalar_pat = rf"'{re.escape(key)}':\s*<'((?:[^'\\]|\\.)*)'>"
    scalar_match = re.search(scalar_pat, blob)
    if not scalar_match:
        return ""
    return scalar_match.group(1).replace("\\'", "'").replace("\\\\", "\\")


def _extract_gvariant_int(blob: str, key: str) -> int:
    pattern = rf"'{re.escape(key)}':\s*<(?:int64|uint64|int32|uint32)?\s*(-?\d+)>"
    match = re.search(pattern, blob)
    return int(match.group(1)) if match else 0


def query_via_gdbus(gdbus_bin: str | None = None) -> dict | None:
    exe = gdbus_bin or shutil.which("gdbus")
    if not exe:
        return None
    proc = subprocess.run(
        [
            exe,
            "call",
            "--session",
            "--dest",
            "org.mpris.MediaPlayer2.spotify",
            "--object-path",
            "/org/mpris/MediaPlayer2",
            "--method",
            "org.freedesktop.DBus.Properties.GetAll",
            "org.mpris.MediaPlayer2.Player",
        ],
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    out = proc.stdout
    status = _extract_gvariant_str(out, "PlaybackStatus")
    if not status:
        return None
    title = _extract_gvariant_str(out, "xesam:title")
    artist = _extract_gvariant_str(out, "xesam:artist")
    pos_us = _extract_gvariant_int(out, "Position")
    dur_us = _extract_gvariant_int(out, "mpris:length")
    return {
        "status": status,
        "title": title,
        "artist": artist,
        "pos_s": pos_us / 1_000_000.0,
        "dur_s": dur_us / 1_000_000.0,
    }


def query_spotify(has_playerctl: bool | None = None, gdbus_bin: str | None = None) -> dict | None:
    use_playerctl = bool(shutil.which("playerctl")) if has_playerctl is None else has_playerctl
    try:
        if use_playerctl:
            info = query_via_playerctl()
            if info is not None:
                return info
        return query_via_gdbus(gdbus_bin=gdbus_bin)
    except (subprocess.TimeoutExpired, OSError):
        return None


def render_output(
    info: dict | None, conky_mode: bool, indent: int = 0, alignr: int = 0
) -> str:
    goto = f"${{goto {indent}}}" if indent > 0 else ""
    goto_sub = f"${{goto {indent + 12}}}" if indent > 0 else "  "
    ar = f"${{alignr {alignr}}}" if alignr > 0 else "${alignr}"

    if not info or info["status"].lower() == "stopped" or not info["title"]:
        msg = "Spotify not running"
        if conky_mode:
            # Keep fixed 3-line height matching active playback
            return f"{goto}${{color3}}{msg}${{color0}}\n${{voffset 2}}\n${{voffset 2}}"
        return msg

    is_playing = info["status"].lower() == "playing"
    # Both ▶ (U+25B6) and ❚❚ (U+275A) are verified present in DejaVu Sans
    icon = "▶" if is_playing else "❚❚"
    state_label = "" if is_playing else "PAUSED"
    title = truncate(info["title"], 22 if state_label else 28)
    artist = truncate(info["artist"] or "Unknown Artist", 30)
    bar_done, bar_rest = build_progress_bar_parts(info["pos_s"], info["dur_s"])
    time_str = f"{fmt_time(info['pos_s'])}/{fmt_time(info['dur_s'])}" if info["dur_s"] > 0 else "--:--"

    if conky_mode:
        icon_color = "${color2}" if is_playing else "${color5}"
        paused_tag = f"{ar}${{color5}}{state_label}${{color0}}" if state_label else ""
        bar_color = "${color1}" if is_playing else "${color3}"
        lines = [
            f"{goto}{icon_color}${{font DejaVu Sans:size=10.5}}{icon}${{font}}${{color0}} {title}{paused_tag}",
            f"${{voffset 2}}{goto_sub}${{color3}}{artist}${{color0}}",
            (
                f"${{voffset 2}}{goto_sub}${{font DejaVu Sans:size=10}}{bar_color}{bar_done}${{color3}}{bar_rest}${{font}}"
                f"{ar}${{color3}}{time_str}${{color0}}"
            ),
        ]
        return "\n".join(lines)

    suffix = f"  [{state_label}]" if state_label else ""
    return "\n".join(
        [
            f"{icon} {title}{suffix}",
            f"  {artist}",
            f"  {bar_done}{bar_rest}  {time_str}",
        ]
    )


def atomic_write(path: pathlib.Path, content: str) -> None:
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(content + "\n", encoding="utf-8")
    os.replace(tmp_path, path)


def parse_flag_value(args: list[str], flag: str) -> str | None:
    for idx, arg in enumerate(args):
        if arg == flag and idx + 1 < len(args):
            return args[idx + 1]
        if arg.startswith(f"{flag}="):
            return arg.split("=", 1)[1]
    return None


def run_daemon(
    out_path: pathlib.Path,
    pid_path: pathlib.Path | None,
    conky_mode: bool,
    indent: int = 0,
    alignr: int = 0,
) -> int:
    running = True

    def handle_stop(_signum: int, _frame: object) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, handle_stop)
    signal.signal(signal.SIGINT, handle_stop)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if pid_path is not None:
        try:
            pid_path.write_text(f"{os.getpid()}\n", encoding="utf-8")
        except OSError:
            pass

    has_playerctl = bool(shutil.which("playerctl"))
    gdbus_bin = shutil.which("gdbus")
    last_written: str | None = None

    try:
        while running:
            t0 = time.monotonic()
            info = query_spotify(has_playerctl=has_playerctl, gdbus_bin=gdbus_bin)
            rendered = render_output(info, conky_mode=conky_mode, indent=indent, alignr=alignr)
            if rendered != last_written:
                try:
                    atomic_write(out_path, rendered)
                    last_written = rendered
                except OSError:
                    pass

            # Adaptive cadence: 0.5s while playing for crisp 1s ticking & fast skip response,
            # 1.0s while paused, 2.0s when Spotify is not running.
            if info and info["status"].lower() == "playing":
                interval = 0.5
            elif info and info["status"].lower() == "paused":
                interval = 1.0
            else:
                interval = 2.0

            elapsed = time.monotonic() - t0
            sleep_for = max(0.1, interval - elapsed)
            # Wake quickly on SIGTERM
            end_at = time.monotonic() + sleep_for
            while running and time.monotonic() < end_at:
                time.sleep(min(0.2, max(0.0, end_at - time.monotonic())))
    finally:
        if pid_path is not None:
            try:
                if pid_path.is_file() and pid_path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                    pid_path.unlink(missing_ok=True)
            except OSError:
                pass
    return 0


def main() -> int:
    args = sys.argv[1:]
    conky_mode = "--conky" in args
    indent_raw = parse_flag_value(args, "--indent")
    alignr_raw = parse_flag_value(args, "--alignr")
    try:
        indent = int(indent_raw) if indent_raw else 0
    except ValueError:
        indent = 0
    try:
        alignr = int(alignr_raw) if alignr_raw else 0
    except ValueError:
        alignr = 0

    if "--daemon" in args:
        runtime_dir = default_runtime_dir()
        out_arg = parse_flag_value(args, "--out")
        pid_arg = parse_flag_value(args, "--pidfile")
        out_path = pathlib.Path(out_arg) if out_arg else runtime_dir / "epcot_spotify.conky"
        pid_path = pathlib.Path(pid_arg) if pid_arg else runtime_dir / "epcot_spotify.pid"
        return run_daemon(
            out_path=out_path,
            pid_path=pid_path,
            conky_mode=True if "--plain" not in args else conky_mode,
            indent=indent,
            alignr=alignr,
        )

    info = query_spotify()
    print(render_output(info, conky_mode=conky_mode, indent=indent, alignr=alignr))
    return 0


if __name__ == "__main__":
    sys.exit(main())
