#!/usr/bin/env python3
"""EPCOT Conky Disney World Wait Times Widget — ThemeParks.wiki v1 API."""

from __future__ import annotations

import concurrent.futures
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request

BASE_URL = "https://api.themeparks.wiki/v1"
CACHE_FILE = pathlib.Path(__file__).resolve().parent / "disney_ids.json"
TIMEOUT = 5

TARGETS = [
    {
        "key": "big_thunder",
        "label": "Big Thunder Mtn",
        "park_match": "magic kingdom",
        "name_match": "big thunder mountain railroad",
    },
    {
        "key": "runaway_railway",
        "label": "Runaway Railway",
        "park_match": "hollywood studios",
        "name_match": "mickey & minnie's runaway railway",
    },
    {
        "key": "flight_of_passage",
        "label": "Flight of Passage",
        "park_match": "animal kingdom",
        "name_match": "avatar flight of passage",
    },
    {
        "key": "cosmic_rewind",
        "label": "Cosmic Rewind",
        "park_match": "epcot",
        "name_match": "guardians of the galaxy: cosmic rewind",
    },
]


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'").replace("‘", "'").replace("–", "-")
    return re.sub(r"\s+", " ", text).strip()


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "epcot-conky/1.0",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_and_cache_ids() -> dict[str, dict]:
    dest_data = fetch_json(f"{BASE_URL}/destinations")
    wdw_parks: list[dict] = []
    for dest in dest_data.get("destinations") or []:
        if "walt disney world" in normalize(str(dest.get("name") or "")):
            wdw_parks = dest.get("parks") or []
            break

    if not wdw_parks:
        raise RuntimeError("Walt Disney World destination not found")

    park_ids: dict[str, tuple[str, str]] = {}
    for target in TARGETS:
        for park in wdw_parks:
            pname = str(park.get("name") or "")
            if target["park_match"] in normalize(pname):
                park_ids[target["key"]] = (str(park["id"]), pname)
                break

    unique_parks = {pid: pname for pid, pname in park_ids.values()}
    park_children: dict[str, list[dict]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = {
            pool.submit(fetch_json, f"{BASE_URL}/entity/{pid}/children"): pid
            for pid in unique_parks
        }
        for fut in concurrent.futures.as_completed(futs):
            pid = futs[fut]
            data = fut.result()
            park_children[pid] = data.get("children") or []

    resolved: dict[str, dict] = {}
    for target in TARGETS:
        key = target["key"]
        if key not in park_ids:
            continue
        pid, pname = park_ids[key]
        want = normalize(target["name_match"])
        matched = None
        for child in park_children.get(pid, []):
            cname = normalize(str(child.get("name") or ""))
            if cname == want or want in cname:
                if child.get("entityType") == "ATTRACTION" or matched is None:
                    matched = child
                    if child.get("entityType") == "ATTRACTION":
                        break
        if matched and matched.get("id"):
            resolved[key] = {
                "id": str(matched["id"]),
                "name": str(matched.get("name") or target["label"]),
                "label": target["label"],
                "park": pname,
            }

    if len(resolved) == len(TARGETS):
        CACHE_FILE.write_text(json.dumps(resolved, indent=2) + "\n", encoding="utf-8")
    return resolved


def load_ids() -> dict[str, dict]:
    if CACHE_FILE.is_file():
        try:
            cached = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and all(
                t["key"] in cached and cached[t["key"]].get("id") for t in TARGETS
            ):
                return cached
        except (OSError, json.JSONDecodeError):
            pass
    return resolve_and_cache_ids()


def fetch_live_entity(entity_id: str) -> dict | None:
    data = fetch_json(f"{BASE_URL}/entity/{entity_id}/live")
    live_list = data.get("liveData") or []
    for entry in live_list:
        if str(entry.get("id") or "") == entity_id:
            return entry
    return live_list[0] if live_list else None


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


def format_status(entry: dict | None, conky_mode: bool) -> tuple[str, str]:
    """Returns (dot_color_tag, formatted_status_string)."""
    if not entry:
        return "${color3}", "${color3}N/A${color0}" if conky_mode else "N/A"

    status = str(entry.get("status") or "UNKNOWN").upper()
    queue = entry.get("queue") or {}

    if status == "OPERATING":
        standby = (queue.get("STANDBY") or {}).get("waitTime")
        if isinstance(standby, (int, float)):
            mins = int(standby)
            text = f"{mins} min"
            if not conky_mode:
                return "", text
            if mins <= 30:
                color = "${color4}"
            elif mins <= 65:
                color = "${color2}"
            else:
                color = "${color5}"
            return color, f"{color}{text}${{color0}}"
        if "BOARDING_GROUP" in queue:
            return "${color1}", "${color1}VQ${color0}" if conky_mode else "VQ"
        return "${color4}", "${color4}OPEN${color0}" if conky_mode else "OPEN"

    if status == "DOWN":
        return "${color6}", "${color6}DOWN${color0}" if conky_mode else "DOWN"
    if status == "REFURBISHMENT":
        return "${color5}", "${color5}REFURB${color0}" if conky_mode else "REFURB"
    if status == "CLOSED":
        return "${color3}", "${color3}CLOSED${color0}" if conky_mode else "CLOSED"
    return "${color3}", f"${{color3}}{status}${{color0}}" if conky_mode else status


def render_line(
    label: str,
    entry: dict | None,
    conky_mode: bool,
    goto: str = "",
    ar: str = "${alignr}",
) -> str:
    dot_color, status_str = format_status(entry, conky_mode)
    if conky_mode:
        return f"{goto}{dot_color}•${{color0}} {label}{ar}{status_str}"
    return f"{label:<19} {status_str}"


def run_self_test() -> int:
    samples = [
        ("Big Thunder Mtn", {"status": "OPERATING", "queue": {"STANDBY": {"waitTime": 35}}}),
        ("Runaway Railway", {"status": "DOWN", "queue": {}}),
        ("Flight of Passage", {"status": "CLOSED", "queue": {}}),
        ("Cosmic Rewind", {"status": "REFURBISHMENT", "queue": {}}),
    ]
    for label, mock in samples:
        print(render_line(label, mock, conky_mode=False))
    return 0


def main() -> int:
    args = sys.argv[1:]
    if "--self-test" in args:
        return run_self_test()

    conky_mode = "--conky" in args
    full_names = "--full" in args
    indent = parse_int_flag(args, "--indent", 0)
    alignr = parse_int_flag(args, "--alignr", 0)
    goto = f"${{goto {indent}}}" if indent > 0 else ""
    ar = f"${{alignr {alignr}}}" if alignr > 0 else "${alignr}"

    try:
        ids = load_ids()
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError, OSError):
        msg = "Disney waits offline"
        if conky_mode:
            print(f"{goto}${{color3}}{msg}${{color0}}\n${{voffset 3}}\n${{voffset 3}}\n${{voffset 3}}")
        else:
            print(msg)
        return 0

    live_results: dict[str, dict | None] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = {
            pool.submit(fetch_live_entity, ids[t["key"]]["id"]): t["key"]
            for t in TARGETS
            if t["key"] in ids
        }
        for fut in concurrent.futures.as_completed(futs):
            key = futs[fut]
            try:
                live_results[key] = fut.result()
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
                live_results[key] = None

    for idx, target in enumerate(TARGETS):
        key = target["key"]
        entry_meta = ids.get(key, {})
        if full_names:
            raw_name = str(entry_meta.get("name") or target["label"])
            # Keep Cosmic Rewind cleanly readable without crowding the wait time
            label = raw_name.replace("Guardians of the Galaxy: ", "Guardians: ")
        else:
            label = str(entry_meta.get("label") or target["label"])
        vpad = "${voffset 3}" if (conky_mode and idx > 0) else ""
        print(vpad + render_line(label, live_results.get(key), conky_mode, goto=goto, ar=ar))

    return 0


if __name__ == "__main__":
    sys.exit(main())
