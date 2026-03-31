#!/usr/bin/env python3
"""
England Hockey Stats Scraper
Scrapes the South Central Women's Premier Division 1 fixtures and results
for the 2025-2026 season from the England Hockey API.

Usage:
    python3 scrape.py [--output fixtures.csv] [--no-details]

The --no-details flag skips individual fixture detail fetches (faster, but
no scorer / card data).
"""

import argparse
import csv
import os
import sys
import time
from datetime import datetime

import requests

# ---------------------------------------------------------------------------
# Configuration – extracted from the competition page HTML
# ---------------------------------------------------------------------------

API_BASE = "https://eh-dw-prod.azurewebsites.net/api"

# The API key is embedded in the England Hockey competition page HTML as the
# data-url-key attribute on the element with data-module="competitions-table".
# Set the EH_API_KEY environment variable, or pass --api-key on the CLI.
# Example key location in page source:
#   data-url-key="<key>"
API_KEY = os.environ.get("EH_API_KEY", "")

COMPETITION_ID = "3a02b6d6-8dd9-4f37-9852-0bda840bd03d"

COMPETITION_PAGE = (
    "https://southcentral.englandhockey.co.uk/competitions/"
    "2025-2026-4570603-adult-south-central-womens-group-4570707-"
    "south-central-womens-premier-division-1"
)

CSV_COLUMNS = [
    "fixture_id",
    "fixture_url",
    "fixture_date",
    "fixture_time",
    "home_team",
    "away_team",
    "home_club",
    "away_club",
    "home_score",
    "away_score",
    "home_shootout_score",
    "away_shootout_score",
    "result",
    "status",
    "walkover",
    "venue",
    "match_notes",
    "home_scorers",
    "away_scorers",
    "home_field_goals",
    "home_penalty_corners",
    "home_penalty_strokes",
    "away_field_goals",
    "away_penalty_corners",
    "away_penalty_strokes",
    "home_green_cards",
    "home_yellow_cards",
    "home_red_cards",
    "away_green_cards",
    "away_yellow_cards",
    "away_red_cards",
    "competition",
    "season",
    "match_day",
]

HEADERS = {
    "Content-Type": "application/json;charset=UTF-8",
    "x-functions-key": API_KEY,
}


# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------


def api_get(path: str, retries: int = 3) -> dict | list | None:
    """GET from the API with basic retry logic."""
    url = f"{API_BASE}{path}"
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            return resp.json()
        except requests.HTTPError as exc:
            print(f"  HTTP {exc.response.status_code} for {url}", file=sys.stderr)
            return None
        except requests.RequestException as exc:
            if attempt < retries - 1:
                wait = 2 ** attempt
                print(
                    f"  Request error ({exc}), retrying in {wait}s…", file=sys.stderr
                )
                time.sleep(wait)
            else:
                print(f"  Failed after {retries} attempts: {exc}", file=sys.stderr)
                return None
    return None


# ---------------------------------------------------------------------------
# Extraction helpers
# ---------------------------------------------------------------------------


def format_events(events: list, event_types: list) -> str:
    """Return a semicolon-separated 'Name (min)' list for given event types."""
    hits = [
        f"{e['displayName']} ({e['minute']}')"
        for e in events
        if e.get("eventType") in event_types and e.get("consent", True)
    ]
    return "; ".join(hits)


def parse_fixture(fix: dict, match_day: str) -> dict:
    """Convert a raw fixture dict into a flat CSV row."""
    home = fix.get("homeTeam") or {}
    away = fix.get("awayTeam") or {}

    home_events = fix.get("homeTeamEvents") or []
    away_events = fix.get("awayTeamEvents") or []

    # Fall back: split combined fixtureEvents by teamId if per-team lists empty
    if not home_events and not away_events:
        all_events = fix.get("fixtureEvents") or []
        home_id = fix.get("homeTeamId", "")
        away_id = fix.get("awayTeamId", "")
        home_events = [e for e in all_events if e.get("teamId") == home_id]
        away_events = [e for e in all_events if e.get("teamId") == away_id]

    goal_types = ["FG", "PC", "PS"]

    fixture_id = fix.get("id", "")
    fixture_url = (
        f"https://southcentral.englandhockey.co.uk/fixtures/{fixture_id}"
        if fixture_id
        else ""
    )

    raw_date = fix.get("fixtureDate", "")
    try:
        date_obj = datetime.fromisoformat(raw_date)
        fixture_date = date_obj.strftime("%Y-%m-%d")
    except (ValueError, TypeError):
        fixture_date = raw_date

    return {
        "fixture_id": fixture_id,
        "fixture_url": fixture_url,
        "fixture_date": fixture_date,
        "fixture_time": fix.get("fixtureTime", ""),
        "home_team": home.get("teamName", ""),
        "away_team": away.get("teamName", ""),
        "home_club": home.get("clubName", ""),
        "away_club": away.get("clubName", ""),
        "home_score": fix.get("homeTeamScore", ""),
        "away_score": fix.get("awayTeamScore", ""),
        "home_shootout_score": fix.get("homeTeamShootoutScore", ""),
        "away_shootout_score": fix.get("awayTeamShootoutScore", ""),
        "result": fix.get("headToHeadStatusDescription", ""),
        "status": fix.get("statusDescription", ""),
        "walkover": fix.get("walkover", ""),
        "venue": fix.get("venue", ""),
        "match_notes": fix.get("matchNotes", ""),
        "home_scorers": format_events(home_events, goal_types),
        "away_scorers": format_events(away_events, goal_types),
        "home_field_goals": format_events(home_events, ["FG"]),
        "home_penalty_corners": format_events(home_events, ["PC"]),
        "home_penalty_strokes": format_events(home_events, ["PS"]),
        "away_field_goals": format_events(away_events, ["FG"]),
        "away_penalty_corners": format_events(away_events, ["PC"]),
        "away_penalty_strokes": format_events(away_events, ["PS"]),
        "home_green_cards": format_events(home_events, ["GC"]),
        "home_yellow_cards": format_events(home_events, ["YC"]),
        "home_red_cards": format_events(home_events, ["RC"]),
        "away_green_cards": format_events(away_events, ["GC"]),
        "away_yellow_cards": format_events(away_events, ["YC"]),
        "away_red_cards": format_events(away_events, ["RC"]),
        "competition": fix.get("competitionName", ""),
        "season": fix.get("season", ""),
        "match_day": match_day,
    }


# ---------------------------------------------------------------------------
# Main scraping logic
# ---------------------------------------------------------------------------


def get_matchdays() -> list:
    """Return sorted list of matchday date strings for the competition."""
    data = api_get(f"/competitions/{COMPETITION_ID}/matchdays")
    if not data or not isinstance(data, dict):
        print("ERROR: could not fetch matchdays", file=sys.stderr)
        sys.exit(1)
    days = data.get("matchDays", [])
    return sorted({d["id"] for d in days if d.get("id")})


def get_fixtures_for_matchday(match_day: str) -> list:
    """Return raw fixture list for a given matchday date string."""
    data = api_get(f"/competitions/{COMPETITION_ID}/matchdays/{match_day}")
    if data is None:
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("fixtures", data.get("competitionFixtures", []))
    return []


def get_fixture_detail(fixture_id: str) -> dict | None:
    """Fetch full fixture detail (includes scorer/card events)."""
    return api_get(f"/fixtures/{fixture_id}")


def scrape_all(fetch_details: bool = True) -> list:
    """Scrape all fixtures for the season and return a list of row dicts."""
    print(f"Fetching matchday schedule for competition {COMPETITION_ID}…")
    matchdays = get_matchdays()
    print(f"Found {len(matchdays)} matchdays: {matchdays[0]} → {matchdays[-1]}")

    # Pass 1: collect all fixture IDs and basic info from matchday endpoints
    stubs: list = []          # list of (match_day, fixture_dict)
    seen_ids: set = set()

    for i, match_day in enumerate(matchdays, 1):
        print(f"  [{i}/{len(matchdays)}] {match_day} … ", end="", flush=True)
        fixtures = get_fixtures_for_matchday(match_day)
        day_count = 0
        for fix in fixtures:
            fid = fix.get("id", "")
            if fid in seen_ids:
                continue
            seen_ids.add(fid)
            stubs.append((match_day, fix))
            day_count += 1
        print(f"{day_count} fixtures")
        time.sleep(0.2)

    print(f"\nTotal fixtures collected: {len(stubs)}")

    rows = []

    if not fetch_details:
        # Quick mode: use stub data only (no scorer info)
        for match_day, fix in stubs:
            rows.append(parse_fixture(fix, match_day))
        return rows

    # Pass 2: fetch individual fixture details for scorer / card data
    print("\nFetching individual fixture details for scorer data…")
    for i, (match_day, stub) in enumerate(stubs, 1):
        fid = stub.get("id", "")
        home = (stub.get("homeTeam") or {}).get("teamName", "?")
        away = (stub.get("awayTeam") or {}).get("teamName", "?")
        print(f"  [{i}/{len(stubs)}] {home} vs {away} … ", end="", flush=True)

        detail = get_fixture_detail(fid) if fid else None
        if detail:
            # Preserve match_day from our stub (not in detail response)
            rows.append(parse_fixture(detail, match_day))
            events = len(detail.get("fixtureEvents") or [])
            print(f"ok ({events} events)")
        else:
            # Fall back to stub data
            rows.append(parse_fixture(stub, match_day))
            print("fallback (no detail)")
        time.sleep(0.25)

    return rows


def write_csv(rows: list, output_path: str) -> None:
    """Write rows to a CSV file."""
    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nWrote {len(rows)} rows to {output_path}")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape England Hockey stats")
    parser.add_argument(
        "--output",
        default="fixtures.csv",
        help="Output CSV file path (default: fixtures.csv)",
    )
    parser.add_argument(
        "--no-details",
        action="store_true",
        help="Skip individual fixture fetches (faster, no scorer data)",
    )
    parser.add_argument(
        "--api-key",
        default="",
        help=(
            "England Hockey API function key. "
            "Alternatively set the EH_API_KEY environment variable. "
            "The key is found in the competition page HTML as the "
            "data-url-key attribute on the competitions-table module."
        ),
    )
    args = parser.parse_args()

    # Resolve API key: CLI flag > env var
    global API_KEY, HEADERS
    if args.api_key:
        API_KEY = args.api_key
    if not API_KEY:
        print(
            "ERROR: No API key provided. "
            "Set EH_API_KEY or use --api-key.",
            file=sys.stderr,
        )
        sys.exit(1)
    HEADERS = {
        "Content-Type": "application/json;charset=UTF-8",
        "x-functions-key": API_KEY,
    }

    rows = scrape_all(fetch_details=not args.no_details)

    results = [r for r in rows if r["status"] == "Result"]
    future = [r for r in rows if r["status"] != "Result"]
    with_scorers = [r for r in rows if r["home_scorers"] or r["away_scorers"]]

    print(f"\nSummary:")
    print(f"  Total fixtures    : {len(rows)}")
    print(f"  With results      : {len(results)}")
    print(f"  Future/pending    : {len(future)}")
    print(f"  With scorer data  : {len(with_scorers)}")

    write_csv(rows, args.output)


if __name__ == "__main__":
    main()
