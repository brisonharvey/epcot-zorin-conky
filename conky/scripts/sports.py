#!/usr/bin/env python3
"""EPCOT Conky Sports Widget — WVU (CFB/MBB), Celtics (NBA), Cowboys (NFL), Yankees (MLB)."""

from __future__ import annotations

import concurrent.futures
import datetime as dt
import json
import sys
import urllib.error
import urllib.request

TIMEOUT = 5

# (league_tag, team_abbr, team_id, espn_sport_path)
TEAMS = [
    ("CFB", "WVU", "277", "football/college-football"),
    ("MBB", "WVU", "277", "basketball/mens-college-basketball"),
    ("NBA", "BOS", "2", "basketball/nba"),
    ("NFL", "DAL", "6", "football/nfl"),
    ("MLB", "NYY", "10", "baseball/mlb"),
]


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


def parse_score(comp: dict) -> str:
    raw = comp.get("score")
    if isinstance(raw, dict):
        val = raw.get("displayValue") or raw.get("value")
        return str(int(val)) if isinstance(val, float) and val.is_integer() else str(val or "0")
    if raw is not None:
        return str(raw)
    return "0"


def format_event_time(iso_str: str) -> str:
    try:
        parsed = dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone()
        now = dt.datetime.now().astimezone()
        if parsed.date() == now.date():
            return parsed.strftime("Today %-I:%M%p").replace("AM", "a").replace("PM", "p")
        if (parsed.date() - now.date()).days <= 7:
            return parsed.strftime("%a %-I:%M%p").replace("AM", "a").replace("PM", "p")
        return parsed.strftime("%b %-d")
    except ValueError:
        return "TBD"


def parse_event(event: dict, team_id: str) -> dict | None:
    comps = event.get("competitions") or []
    if not comps:
        return None
    comp = comps[0]
    competitors = comp.get("competitors") or []
    if len(competitors) < 2:
        return None

    team_entry = None
    opp_entry = None
    for entry in competitors:
        tid = str((entry.get("team") or {}).get("id") or entry.get("id") or "")
        if tid == team_id:
            team_entry = entry
        else:
            opp_entry = entry
    if not team_entry or not opp_entry:
        return None

    status_type = (comp.get("status") or event.get("status") or {}).get("type") or {}
    state = str(status_type.get("state") or "pre")  # in, pre, post
    short_detail = str(status_type.get("shortDetail") or status_type.get("detail") or "")

    opp_team = opp_entry.get("team") or {}
    opp_abbr = str(opp_team.get("abbreviation") or opp_team.get("shortDisplayName") or "OPP")[:5]
    is_home = team_entry.get("homeAway") == "home"
    prefix = "vs" if is_home else "@"

    team_score = parse_score(team_entry)
    opp_score = parse_score(opp_entry)
    team_won = bool(team_entry.get("winner"))
    opp_won = bool(opp_entry.get("winner"))
    is_tie = (not team_won) and (not opp_won) and (team_score == opp_score)
    date_str = str(comp.get("date") or event.get("date") or "")

    try:
        event_dt = dt.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except ValueError:
        event_dt = dt.datetime.min.replace(tzinfo=dt.timezone.utc)

    return {
        "state": state,
        "short_detail": short_detail,
        "opp_abbr": opp_abbr,
        "prefix": prefix,
        "team_score": team_score,
        "opp_score": opp_score,
        "team_won": team_won,
        "is_tie": is_tie,
        "date_str": date_str,
        "event_dt": event_dt,
    }


def load_team(
    league: str, team_abbr: str, team_id: str, path: str
) -> tuple[str, dict | None, str | None]:
    key = f"{league}:{team_abbr}"
    scoreboard_url = f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard"
    schedule_url = f"https://site.api.espn.com/apis/site/v2/sports/{path}/teams/{team_id}/schedule"

    try:
        sb = fetch_json(scoreboard_url)
        for ev in sb.get("events") or []:
            parsed = parse_event(ev, team_id)
            if parsed and parsed["state"] == "in":
                return key, parsed, None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        pass

    try:
        sched = fetch_json(schedule_url)
        raw_events = sched.get("events") or []
        if not raw_events:
            # During bowl/postseason or offseason, fall back to regular season schedule.
            sched_reg = fetch_json(f"{schedule_url}?seasontype=2")
            raw_events = sched_reg.get("events") or []
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return key, None, "Offline"

    parsed_events = [p for ev in raw_events if (p := parse_event(ev, team_id))]
    if not parsed_events:
        return key, None, "Offseason"

    now = dt.datetime.now(dt.timezone.utc)
    in_progress = [e for e in parsed_events if e["state"] == "in"]
    if in_progress:
        return key, in_progress[0], None

    upcoming = sorted(
        [e for e in parsed_events if e["state"] == "pre" and e["event_dt"] >= now - dt.timedelta(hours=6)],
        key=lambda e: e["event_dt"],
    )
    completed = sorted(
        [e for e in parsed_events if e["state"] == "post"],
        key=lambda e: e["event_dt"],
    )

    # Prefer a game coming up within 7 days, else most recent completed final, else next scheduled game
    if upcoming and (upcoming[0]["event_dt"] - now) <= dt.timedelta(days=7):
        return key, upcoming[0], None
    if completed:
        return key, completed[-1], None
    if upcoming:
        return key, upcoming[0], None
    return key, None, "Offseason"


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


def render_team(
    league: str,
    team_abbr: str,
    game: dict | None,
    note: str | None,
    conky_mode: bool,
    goto: str = "",
    team_goto: str = " ",
    ar: str = "${alignr}",
) -> str:
    tag = f"{league:<3}"
    if not game:
        status = note or "No games"
        if conky_mode:
            return f"{goto}${{color2}}{league}${{color0}}{team_goto}{team_abbr}{ar}${{color3}}{status}${{color0}}"
        return f"{tag}  {team_abbr}  ({status})"

    state = game["state"]
    if state == "in":
        matchup = f"{team_abbr}  {game['team_score']}–{game['opp_score']} {game['opp_abbr']}"
        clock = game["short_detail"] or "LIVE"
        if conky_mode:
            return f"{goto}${{color2}}{league}${{color0}}{team_goto}{matchup}{ar}${{color4}}{clock}${{color0}}"
        return f"{tag}  {matchup}  [{clock}]"

    if state == "pre":
        matchup = f"{team_abbr} {game['prefix']} {game['opp_abbr']}"
        when = format_event_time(game["date_str"])
        if conky_mode:
            return f"{goto}${{color2}}{league}${{color0}}{team_goto}{matchup}{ar}${{color3}}{when}${{color0}}"
        return f"{tag}  {matchup}  ({when})"

    # state == "post"
    if game["is_tie"]:
        wl, wl_color = "T", "${color5}"
    elif game["team_won"]:
        wl, wl_color = "W", "${color4}"
    else:
        wl, wl_color = "L", "${color6}"

    score_part = f"{game['team_score']}–{game['opp_score']} {game['prefix']} {game['opp_abbr']}"
    if conky_mode:
        return (
            f"{goto}${{color2}}{league}${{color0}}{team_goto}{team_abbr}  {wl_color}{wl}${{color0}} {score_part}"
            f"{ar}${{color3}}FINAL${{color0}}"
        )
    return f"{tag}  {team_abbr} {wl} {score_part}  [FINAL]"


def main() -> int:
    args = sys.argv[1:]
    conky_mode = "--conky" in args
    indent = parse_int_flag(args, "--indent", 0)
    alignr = parse_int_flag(args, "--alignr", 0)
    goto = f"${{goto {indent}}}" if indent > 0 else ""
    team_goto = f"${{goto {indent + 42}}}" if indent > 0 else " "
    ar = f"${{alignr {alignr}}}" if alignr > 0 else "${alignr}"

    results: dict[str, tuple[dict | None, str | None]] = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(TEAMS)) as pool:
        futures = {
            pool.submit(load_team, league, abbr, tid, path): f"{league}:{abbr}"
            for league, abbr, tid, path in TEAMS
        }
        for fut in concurrent.futures.as_completed(futures):
            key = futures[fut]
            try:
                res_key, game, note = fut.result()
                results[res_key] = (game, note)
            except Exception:
                results[key] = (None, "Unavailable")

    for idx, (league, abbr, _, _) in enumerate(TEAMS):
        key = f"{league}:{abbr}"
        game, note = results.get(key, (None, "Unavailable"))
        vpad = "${voffset 7}" if (conky_mode and idx > 0) else ""
        print(vpad + render_team(league, abbr, game, note, conky_mode, goto=goto, team_goto=team_goto, ar=ar))

    return 0


if __name__ == "__main__":
    sys.exit(main())
