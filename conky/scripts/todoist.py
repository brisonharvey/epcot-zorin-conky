#!/usr/bin/env python3
"""EPCOT Conky Todoist Widget — fetches up to 5 tasks due today or overdue.

Uses Todoist Unified API v1 with:
  * Short-lived shared tmpfs cache (prevents duplicate calls across multiple monitors)
  * Automatic retry + /api/v1/tasks client-side filter fallback on transient 5xx (e.g. 503)
  * Stale-cache fallback so brief Todoist API hiccups don't wipe the widget
"""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ENV_PATH = pathlib.Path.home() / ".config" / "conky" / ".env"
FILTER_URL = "https://api.todoist.com/api/v1/tasks/filter"
TASKS_URL = "https://api.todoist.com/api/v1/tasks"
MAX_TASKS = 5
TIMEOUT = 6
FRESH_CACHE_SECONDS = 30
STALE_CACHE_SECONDS = 7200  # Keep last good tasks up to 2h during transient 5xx/offline


def cache_path() -> pathlib.Path:
    xdg = os.environ.get("XDG_RUNTIME_DIR")
    base = pathlib.Path(xdg) if (xdg and os.path.isdir(xdg)) else pathlib.Path("/tmp")
    return base / "epcot_todoist_cache.json"


def read_cache() -> tuple[float, list[dict]] | None:
    path = cache_path()
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        ts = float(payload.get("ts") or 0.0)
        tasks = payload.get("tasks")
        if isinstance(tasks, list):
            return ts, tasks
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return None
    return None


def write_cache(tasks: list[dict]) -> None:
    path = cache_path()
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps({"ts": time.time(), "tasks": tasks}), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def load_token() -> str | None:
    token = os.environ.get("TODOIST_API_TOKEN", "").strip()
    if token:
        return token
    if ENV_PATH.is_file():
        try:
            for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[len("export ") :].strip()
                key, value = line.split("=", 1)
                if key.strip() == "TODOIST_API_TOKEN":
                    cleaned = value.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
        except OSError:
            return None
    return None


def truncate(text: str, max_len: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= max_len else text[: max_len - 1].rstrip() + "…"


def _api_get(url: str, token: str) -> list[dict]:
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "epcot-conky/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        return list(payload.get("results") or payload.get("items") or [])
    return []


def fetch_tasks(token: str) -> list[dict]:
    filter_query = urllib.parse.urlencode({"query": "today | overdue", "limit": 20})
    filter_url = f"{FILTER_URL}?{filter_query}"

    # Try /api/v1/tasks/filter with 1 retry on transient 5xx/network hiccups
    last_err: Exception | None = None
    for attempt in range(2):
        try:
            return _api_get(filter_url, token)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise
            last_err = exc
            if exc.code >= 500 and attempt == 0:
                time.sleep(1.0)
                continue
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_err = exc
            if attempt == 0:
                time.sleep(0.8)
                continue
            break

    # Fallback to /api/v1/tasks and filter due <= today locally if /filter returned 5xx
    try:
        all_tasks = _api_get(f"{TASKS_URL}?limit=100", token)
        today_iso = dt.date.today().isoformat()
        filtered = []
        for task in all_tasks:
            due_date = str((task.get("due") or {}).get("date") or "")[:10]
            if due_date and due_date <= today_iso:
                filtered.append(task)
        return filtered
    except Exception:
        if last_err is not None:
            raise last_err
        raise


def parse_due_meta(task: dict, today_iso: str) -> tuple[bool, str]:
    due = task.get("due") or {}
    due_date_raw = str(due.get("date") or "")
    due_date_only = due_date_raw[:10]
    is_overdue = bool(due_date_only and due_date_only < today_iso)

    if is_overdue:
        return True, "OVERDUE"

    due_dt_raw = due.get("datetime") or (due_date_raw if "T" in due_date_raw else "")
    if due_dt_raw:
        try:
            parsed = dt.datetime.fromisoformat(due_dt_raw.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone()
            return False, parsed.strftime("%-I:%M%p").lower()
        except ValueError:
            pass
    return False, ""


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
    indent = parse_int_flag(args, "--indent", 0)
    alignr = parse_int_flag(args, "--alignr", 0)
    pad_lines = parse_int_flag(args, "--pad", 0) if conky_mode else 0
    max_chars_cfg = parse_int_flag(args, "--maxchars", 36)
    goto = f"${{goto {indent}}}" if indent > 0 else ""
    ar = f"${{alignr {alignr}}}" if alignr > 0 else "${alignr}"

    def emit(lines: list[str]) -> int:
        if conky_mode and lines:
            spaced = [lines[0]] + [f"${{voffset 4}}{ln}" for ln in lines[1:]]
        else:
            spaced = list(lines)
        while len(spaced) < pad_lines:
            spaced.append("${voffset 4}" if conky_mode else "")
        print("\n".join(spaced))
        return 0

    token = load_token()
    if not token:
        msg = "Set TODOIST_API_TOKEN in .env"
        return emit([f"{goto}${{color3}}{msg}${{color0}}" if conky_mode else msg])

    cached = read_cache()
    now_ts = time.time()
    tasks: list[dict] | None = None

    if cached and (now_ts - cached[0]) < FRESH_CACHE_SECONDS and "--no-cache" not in args:
        tasks = cached[1]
    else:
        try:
            tasks = fetch_tasks(token)
            write_cache(tasks)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                msg = "Todoist token invalid (401/403)"
                return emit([f"{goto}${{color5}}{msg}${{color0}}" if conky_mode else msg])
            if cached and (now_ts - cached[0]) < STALE_CACHE_SECONDS:
                tasks = cached[1]
            else:
                msg = f"Todoist busy ({exc.code})"
                return emit([f"{goto}${{color5}}{msg}${{color0}}" if conky_mode else msg])
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            if cached and (now_ts - cached[0]) < STALE_CACHE_SECONDS:
                tasks = cached[1]
            else:
                msg = "Todoist offline"
                return emit([f"{goto}${{color3}}{msg}${{color0}}" if conky_mode else msg])

    if not tasks:
        if conky_mode:
            return emit([f"{goto}${{color4}}✓${{color3}} All clear for today${{color0}}"])
        return emit(["✓ All clear for today"])

    today_iso = dt.date.today().isoformat()
    enriched = []
    for task in tasks:
        is_overdue, tag = parse_due_meta(task, today_iso)
        priority = int(task.get("priority") or 1)
        due_str = str((task.get("due") or {}).get("date") or "9999-12-31")
        enriched.append((not is_overdue, -priority, due_str, task, is_overdue, tag))

    enriched.sort(key=lambda item: (item[0], item[1], item[2]))

    out_lines: list[str] = []
    for _, _, _, task, is_overdue, tag in enriched[:MAX_TASKS]:
        max_chars = (max_chars_cfg - 8) if tag else max_chars_cfg
        title = truncate(str(task.get("content") or "Untitled"), max_chars)
        priority = int(task.get("priority") or 1)

        if conky_mode:
            if is_overdue:
                bullet = "${color6}!${color0}"
                right = f"{ar}${{color6}}{tag}${{color0}}"
            else:
                bullet_color = "${color1}" if priority >= 4 else "${color2}"
                bullet = f"{bullet_color}•${{color0}}"
                right = f"{ar}${{color3}}{tag}${{color0}}" if tag else ""
            out_lines.append(f"{goto}{bullet} {title}{right}")
        else:
            prefix = "!" if is_overdue else "•"
            suffix = f"  [{tag}]" if tag else ""
            out_lines.append(f"{prefix} {title}{suffix}")

    return emit(out_lines)


if __name__ == "__main__":
    sys.exit(main())
