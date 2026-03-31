"""
visualise.py — Season summary visualisations for moneyball hockey data.

Reads fixtures.csv and writes PNG files to output/:
  - league_table.png
  - top_scorers.png
  - goal_type_by_team.png
  - goals_by_minute.png
  - discipline.png
"""

import csv
import re
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

CSV_PATH = os.path.join(os.path.dirname(__file__), "fixtures.csv")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

STYLE = "seaborn-v0_8-whitegrid"
plt.style.use(STYLE)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_scorers(cell: str) -> list[tuple[str, int]]:
    """Parse a scorer cell like 'Alice Smith (12'); Bob Jones (34')'
    Returns list of (name, minute) tuples. Skips entries without a parseable minute."""
    if not cell or not cell.strip():
        return []
    results = []
    # split on semicolons
    for entry in cell.split(";"):
        entry = entry.strip()
        if not entry:
            continue
        m = re.search(r"\((\d+)'?\)", entry)
        if m:
            minute = int(m.group(1))
            name = re.sub(r"\s*\(\d+'?\)\s*$", "", entry).strip()
            # normalise extra whitespace in names
            name = re.sub(r"\s+", " ", name)
            if name:
                results.append((name, minute))
    return results


def load_data(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if r.get("status") == "Result"]


# ---------------------------------------------------------------------------
# 1. League table
# ---------------------------------------------------------------------------

def build_league_table(rows: list[dict]) -> list[dict]:
    stats: dict[str, dict] = defaultdict(lambda: dict(P=0, W=0, D=0, L=0, GF=0, GA=0))
    for r in rows:
        hs = int(r["home_score"] or 0)
        aws = int(r["away_score"] or 0)
        ht = r["home_team"]
        at = r["away_team"]
        stats[ht]["P"] += 1
        stats[at]["P"] += 1
        stats[ht]["GF"] += hs
        stats[ht]["GA"] += aws
        stats[at]["GF"] += aws
        stats[at]["GA"] += hs
        if hs > aws:
            stats[ht]["W"] += 1
            stats[at]["L"] += 1
        elif hs < aws:
            stats[at]["W"] += 1
            stats[ht]["L"] += 1
        else:
            stats[ht]["D"] += 1
            stats[at]["D"] += 1

    table = []
    for team, s in stats.items():
        gd = s["GF"] - s["GA"]
        pts = s["W"] * 3 + s["D"]
        table.append(dict(Team=team, P=s["P"], W=s["W"], D=s["D"], L=s["L"],
                          GF=s["GF"], GA=s["GA"], GD=gd, Pts=pts))
    table.sort(key=lambda x: (-x["Pts"], -x["GD"], -x["GF"]))
    return table


def plot_league_table(table: list[dict], out_path: str):
    cols = ["Team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts"]
    cell_text = [[row[c] for c in cols] for row in table]

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.axis("off")
    tbl = ax.table(
        cellText=cell_text,
        colLabels=cols,
        loc="center",
        cellLoc="center",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(11)
    tbl.scale(1, 1.6)

    # Header style
    for j, col in enumerate(cols):
        cell = tbl[0, j]
        cell.set_facecolor("#2c3e50")
        cell.set_text_props(color="white", fontweight="bold")

    # Row striping + highlight top/bottom
    n = len(table)
    for i in range(1, n + 1):
        fc = "#eaf4fb" if i % 2 == 0 else "white"
        for j in range(len(cols)):
            tbl[i, j].set_facecolor(fc)

    # Highlight leader and last place
    for j in range(len(cols)):
        tbl[1, j].set_facecolor("#d5f5e3")        # top
        tbl[n, j].set_facecolor("#fadbd8")        # bottom

    ax.set_title("League Table — Season 2025/26", fontsize=14, fontweight="bold", pad=14)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# 2. Top scorers (stacked FG / PC / PS)
# ---------------------------------------------------------------------------

def collect_goals(rows: list[dict]) -> dict[str, dict[str, int]]:
    """Returns {player: {fg: n, pc: n, ps: n}}"""
    goals: dict[str, dict[str, int]] = defaultdict(lambda: dict(fg=0, pc=0, ps=0))
    cols = [
        ("home_field_goals", "fg"),
        ("home_penalty_corners", "pc"),
        ("home_penalty_strokes", "ps"),
        ("away_field_goals", "fg"),
        ("away_penalty_corners", "pc"),
        ("away_penalty_strokes", "ps"),
    ]
    for r in rows:
        for col, gtype in cols:
            for name, _minute in parse_scorers(r.get(col, "")):
                goals[name][gtype] += 1
    return goals


def plot_top_scorers(goals: dict[str, dict[str, int]], out_path: str, top_n: int = 15):
    totals = {p: sum(g.values()) for p, g in goals.items()}
    top = sorted(totals, key=lambda x: -totals[x])[:top_n]

    players = list(reversed(top))  # bottom = highest scorer for horizontal bar
    fg_vals = [goals[p]["fg"] for p in players]
    pc_vals = [goals[p]["pc"] for p in players]
    ps_vals = [goals[p]["ps"] for p in players]

    y = np.arange(len(players))
    height = 0.6

    fig, ax = plt.subplots(figsize=(10, 7))
    b1 = ax.barh(y, fg_vals, height, label="Field Goal", color="#2980b9")
    b2 = ax.barh(y, pc_vals, height, left=fg_vals, label="Penalty Corner", color="#e67e22")
    ps_left = [fg_vals[i] + pc_vals[i] for i in range(len(players))]
    b3 = ax.barh(y, ps_vals, height, left=ps_left, label="Penalty Stroke", color="#27ae60")

    ax.set_yticks(y)
    ax.set_yticklabels(players, fontsize=10)
    ax.set_xlabel("Goals")
    ax.set_title(f"Top {top_n} Scorers — Season 2025/26", fontsize=14, fontweight="bold")
    ax.legend(loc="lower right")

    # annotate total
    for i, p in enumerate(players):
        total = totals[p]
        ax.text(total + 0.05, i, str(total), va="center", fontsize=9, color="#333333")

    ax.set_xlim(0, max(totals[p] for p in players) + 2)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# 3. Goal type by team (stacked proportional)
# ---------------------------------------------------------------------------

def collect_goals_by_team(rows: list[dict]) -> dict[str, dict[str, int]]:
    team_goals: dict[str, dict[str, int]] = defaultdict(lambda: dict(fg=0, pc=0, ps=0))
    side_map = [
        ("home_team", "home_field_goals", "fg"),
        ("home_team", "home_penalty_corners", "pc"),
        ("home_team", "home_penalty_strokes", "ps"),
        ("away_team", "away_field_goals", "fg"),
        ("away_team", "away_penalty_corners", "pc"),
        ("away_team", "away_penalty_strokes", "ps"),
    ]
    for r in rows:
        for team_col, scorer_col, gtype in side_map:
            team = r[team_col]
            team_goals[team][gtype] += len(parse_scorers(r.get(scorer_col, "")))
    return team_goals


def plot_goal_type_by_team(team_goals: dict[str, dict[str, int]], out_path: str):
    teams = sorted(team_goals.keys())
    totals = {t: sum(team_goals[t].values()) for t in teams}
    # sort by total goals descending
    teams = sorted(teams, key=lambda t: totals[t])

    def pct(t, k):
        tot = totals[t]
        return (team_goals[t][k] / tot * 100) if tot else 0

    fg_pct = [pct(t, "fg") for t in teams]
    pc_pct = [pct(t, "pc") for t in teams]
    ps_pct = [pct(t, "ps") for t in teams]

    y = np.arange(len(teams))
    height = 0.6

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(y, fg_pct, height, label="Field Goal", color="#2980b9")
    ax.barh(y, pc_pct, height, left=fg_pct, label="Penalty Corner", color="#e67e22")
    ps_left = [fg_pct[i] + pc_pct[i] for i in range(len(teams))]
    ax.barh(y, ps_pct, height, left=ps_left, label="Penalty Stroke", color="#27ae60")

    ax.set_yticks(y)
    ax.set_yticklabels(teams, fontsize=10)
    ax.set_xlabel("% of goals")
    ax.set_xlim(0, 100)
    ax.set_title("Goal Type Breakdown by Team — Season 2025/26", fontsize=14, fontweight="bold")
    ax.legend(loc="lower right")

    # annotate raw totals
    for i, t in enumerate(teams):
        ax.text(101, i, f"({totals[t]})", va="center", fontsize=8, color="#555555")

    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# 4. Goals by minute (histogram, 5-min bins)
# ---------------------------------------------------------------------------

def collect_minutes(rows: list[dict]) -> list[int]:
    minutes = []
    cols = [
        "home_field_goals", "home_penalty_corners", "home_penalty_strokes",
        "away_field_goals", "away_penalty_corners", "away_penalty_strokes",
    ]
    for r in rows:
        for col in cols:
            for _name, minute in parse_scorers(r.get(col, "")):
                minutes.append(minute)
    return minutes


def plot_goals_by_minute(minutes: list[int], out_path: str):
    max_min = max(minutes) if minutes else 70
    # bins: 0-5, 5-10, …, up to max_min rounded up to next 5
    bin_max = (max(max_min, 70) // 5 + 1) * 5
    bins = list(range(0, bin_max + 5, 5))

    fig, ax = plt.subplots(figsize=(12, 5))
    n, edges, patches = ax.hist(minutes, bins=bins, color="#2980b9", edgecolor="white", linewidth=0.5)

    # shade last 10 mins differently to indicate injury time / late drama
    for patch, left in zip(patches, edges[:-1]):
        if left >= 60:
            patch.set_facecolor("#e74c3c")

    ax.set_xlabel("Minute", fontsize=11)
    ax.set_ylabel("Goals", fontsize=11)
    ax.set_title("Goals by Minute (5-min bins) — Season 2025/26", fontsize=14, fontweight="bold")
    ax.set_xticks(bins)
    ax.set_xticklabels([str(b) for b in bins], rotation=45, ha="right", fontsize=8)

    legend_patches = [
        mpatches.Patch(color="#2980b9", label="0–60 min"),
        mpatches.Patch(color="#e74c3c", label="60+ min"),
    ]
    ax.legend(handles=legend_patches)

    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# 5. Discipline — yellow cards per team
# ---------------------------------------------------------------------------

def collect_cards(rows: list[dict]) -> dict[str, dict[str, int]]:
    cards: dict[str, dict[str, int]] = defaultdict(lambda: dict(green=0, yellow=0, red=0))
    for r in rows:
        ht = r["home_team"]
        at = r["away_team"]
        cards[ht]["green"]  += len(parse_scorers(r.get("home_green_cards", "")))
        cards[ht]["yellow"] += len(parse_scorers(r.get("home_yellow_cards", "")))
        cards[ht]["red"]    += len(parse_scorers(r.get("home_red_cards", "")))
        cards[at]["green"]  += len(parse_scorers(r.get("away_green_cards", "")))
        cards[at]["yellow"] += len(parse_scorers(r.get("away_yellow_cards", "")))
        cards[at]["red"]    += len(parse_scorers(r.get("away_red_cards", "")))
    return cards


def plot_discipline(cards: dict[str, dict[str, int]], out_path: str):
    # sort by total cards descending; reverse for horizontal bar (highest at top)
    totals = {t: cards[t]["green"] + cards[t]["yellow"] + cards[t]["red"] for t in cards}
    teams = sorted(cards.keys(), key=lambda t: totals[t])  # ascending so invert_yaxis puts highest at top

    green  = [cards[t]["green"]  for t in teams]
    yellow = [cards[t]["yellow"] for t in teams]
    red    = [cards[t]["red"]    for t in teams]

    y = np.arange(len(teams))
    height = 0.55

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(y, green,  height, label="Green cards",  color="#27ae60", edgecolor="#aaa")
    yellow_left = green
    ax.barh(y, yellow, height, left=yellow_left, label="Yellow cards", color="#f1c40f", edgecolor="#aaa")
    red_left = [green[i] + yellow[i] for i in range(len(teams))]
    ax.barh(y, red,    height, left=red_left,    label="Red cards",    color="#e74c3c", edgecolor="#aaa")

    ax.set_yticks(y)
    ax.set_yticklabels(teams, fontsize=10)
    ax.set_xlabel("Cards")
    ax.set_title("Discipline — Cards per Team — Season 2025/26", fontsize=14, fontweight="bold")
    ax.legend()
    ax.invert_yaxis()

    # annotate totals
    max_total = max(totals.values()) if totals else 1
    for i, t in enumerate(teams):
        ax.text(totals[t] + 0.1, i, str(totals[t]), va="center", fontsize=9, color="#333333")
    ax.set_xlim(0, max_total + 2)

    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print(f"Reading {CSV_PATH}")
    rows = load_data(CSV_PATH)
    print(f"  {len(rows)} completed fixtures")

    print("\n1. League table")
    table = build_league_table(rows)
    plot_league_table(table, os.path.join(OUTPUT_DIR, "league_table.png"))

    print("\n2. Top scorers")
    goals = collect_goals(rows)
    plot_top_scorers(goals, os.path.join(OUTPUT_DIR, "top_scorers.png"))

    print("\n3. Goal type by team")
    team_goals = collect_goals_by_team(rows)
    plot_goal_type_by_team(team_goals, os.path.join(OUTPUT_DIR, "goal_type_by_team.png"))

    print("\n4. Goals by minute")
    minutes = collect_minutes(rows)
    print(f"  {len(minutes)} goals with minute data")
    plot_goals_by_minute(minutes, os.path.join(OUTPUT_DIR, "goals_by_minute.png"))

    print("\n5. Discipline")
    cards = collect_cards(rows)
    plot_discipline(cards, os.path.join(OUTPUT_DIR, "discipline.png"))

    print("\nDone. Files in:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
