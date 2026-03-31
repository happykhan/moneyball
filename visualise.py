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
from matplotlib import rcParams
import numpy as np

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

CSV_PATH = os.path.join(os.path.dirname(__file__), "fixtures.csv")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Design system — one place to change everything
# ---------------------------------------------------------------------------

# Palette: slate header + teal/amber/coral accent + muted neutrals
PALETTE = {
    "fg":       "#2A6EBB",   # field goal — deep blue
    "pc":       "#E07B39",   # penalty corner — warm amber
    "ps":       "#3DA580",   # penalty stroke — teal green
    "green":    "#3DA580",   # green card
    "yellow":   "#E8C53A",   # yellow card
    "red":      "#C94040",   # red card
    "hist_main":"#2A6EBB",   # histogram primary
    "hist_late":"#C94040",   # histogram 60+ min
    "header_bg":"#1E3A5F",   # table header background
    "row_even": "#EEF3F9",   # table even-row tint
    "row_odd":  "#FFFFFF",   # table odd-row white
    "top_green":"#D4EDDA",   # league top highlight
    "bot_red":  "#F8D7DA",   # league bottom highlight
    "spine":    "#CCCCCC",   # axis spine colour
    "text":     "#222222",
    "subtext":  "#555555",
}

SEASON = "Season 2025/26"

# Global rcParams for consistent typography and background
rcParams.update({
    "figure.facecolor":  "#FAFAFA",
    "axes.facecolor":    "#FAFAFA",
    "axes.edgecolor":    PALETTE["spine"],
    "axes.linewidth":    0.8,
    "axes.grid":         True,
    "axes.grid.axis":    "x",          # grid on x-axis only for horizontal bars
    "grid.color":        "#E0E0E0",
    "grid.linewidth":    0.6,
    "xtick.color":       PALETTE["subtext"],
    "ytick.color":       PALETTE["subtext"],
    "xtick.labelsize":   9,
    "ytick.labelsize":   10,
    "axes.labelsize":    11,
    "axes.labelcolor":   PALETTE["text"],
    "axes.titlesize":    14,
    "axes.titleweight":  "bold",
    "axes.titlepad":     14,
    "legend.fontsize":   9,
    "legend.framealpha": 0.85,
    "legend.edgecolor":  PALETTE["spine"],
    "font.family":       "sans-serif",
    "font.sans-serif":   ["DejaVu Sans", "Helvetica", "Arial"],
    "text.color":        PALETTE["text"],
    "savefig.facecolor": "#FAFAFA",
})


def _remove_top_right_spines(ax):
    """Remove top and right spines — a classic chart cleaner."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(PALETTE["spine"])
    ax.spines["bottom"].set_color(PALETTE["spine"])


def _tick_off_y(ax):
    """Remove y-axis tick marks (keep labels)."""
    ax.tick_params(axis="y", length=0)


def _tick_off_x(ax):
    """Remove x-axis tick marks."""
    ax.tick_params(axis="x", length=0)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_scorers(cell: str) -> list[tuple[str, int]]:
    """Parse a scorer cell like 'Alice Smith (12'); Bob Jones (34')'
    Returns list of (name, minute) tuples. Skips entries without a parseable minute."""
    if not cell or not cell.strip():
        return []
    results = []
    for entry in cell.split(";"):
        entry = entry.strip()
        if not entry:
            continue
        m = re.search(r"\((\d+)'?\)", entry)
        if m:
            minute = int(m.group(1))
            name = re.sub(r"\s*\(\d+'?\)\s*$", "", entry).strip()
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
    n_rows = len(table)
    n_cols = len(cols)

    # Figure height: header row + data rows, each ~0.45 inches, plus title
    row_h = 0.42
    fig_h = row_h * (n_rows + 1) + 0.9
    fig, ax = plt.subplots(figsize=(12, fig_h))
    ax.axis("off")
    fig.patch.set_facecolor("#FAFAFA")

    # Column widths: Team column wider, others equal
    col_widths = [0.28] + [0.08] * (n_cols - 1)

    tbl = ax.table(
        cellText=[[row[c] for c in cols] for row in table],
        colLabels=cols,
        loc="center",
        cellLoc="center",
        colWidths=col_widths,
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(10)
    tbl.scale(1, row_h / 0.2)   # scale row height to match figure

    # Header row
    for j in range(n_cols):
        cell = tbl[0, j]
        cell.set_facecolor(PALETTE["header_bg"])
        cell.set_text_props(color="white", fontweight="bold", fontsize=10)
        cell.set_edgecolor("white")

    # Data rows — alternating shading + alignment
    for i in range(1, n_rows + 1):
        fc = PALETTE["row_even"] if i % 2 == 0 else PALETTE["row_odd"]
        for j in range(n_cols):
            cell = tbl[i, j]
            cell.set_facecolor(fc)
            cell.set_edgecolor("#E0E0E0")
            # Team name: left-aligned; numbers: right-aligned
            if j == 0:
                cell.set_text_props(ha="left", fontsize=10)
                cell.PAD = 0.05
            else:
                cell.set_text_props(ha="right", fontsize=10)

    # Highlight leader and last place
    highlight = {1: PALETTE["top_green"], n_rows: PALETTE["bot_red"]}
    for row_idx, colour in highlight.items():
        for j in range(n_cols):
            tbl[row_idx, j].set_facecolor(colour)

    # Pts column bold
    for i in range(1, n_rows + 1):
        tbl[i, n_cols - 1].set_text_props(fontweight="bold")

    ax.set_title(f"League Table — {SEASON}", pad=16, color=PALETTE["text"])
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
    players = list(reversed(top))  # bottom = highest scorer

    fg_vals = [goals[p]["fg"] for p in players]
    pc_vals = [goals[p]["pc"] for p in players]
    ps_vals = [goals[p]["ps"] for p in players]
    ps_left = [fg_vals[i] + pc_vals[i] for i in range(len(players))]

    y = np.arange(len(players))
    height = 0.62

    fig, ax = plt.subplots(figsize=(11, 8))
    ax.barh(y, fg_vals, height, label="Field Goal",       color=PALETTE["fg"],  zorder=3)
    ax.barh(y, pc_vals, height, left=fg_vals,             label="Penalty Corner", color=PALETTE["pc"], zorder=3)
    ax.barh(y, ps_vals, height, left=ps_left,             label="Penalty Stroke", color=PALETTE["ps"], zorder=3)

    ax.set_yticks(y)
    ax.set_yticklabels(players, fontsize=10)
    ax.set_xlabel("Goals")
    ax.set_title(f"Top {top_n} Scorers — {SEASON}")
    ax.legend(loc="lower right", frameon=True)

    # Total annotation
    max_val = max(totals[p] for p in players)
    for i, p in enumerate(players):
        total = totals[p]
        ax.text(total + 0.1, i, str(total), va="center", fontsize=9,
                color=PALETTE["subtext"], fontweight="bold")

    ax.set_xlim(0, max_val + 2.5)
    ax.grid(True, axis="x", color="#E0E0E0", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    _remove_top_right_spines(ax)
    _tick_off_y(ax)
    _tick_off_x(ax)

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
    totals = {t: sum(team_goals[t].values()) for t in team_goals}
    teams = sorted(team_goals.keys(), key=lambda t: totals[t])  # ascending → top of chart = most goals

    def pct(t, k):
        tot = totals[t]
        return (team_goals[t][k] / tot * 100) if tot else 0

    fg_pct = [pct(t, "fg") for t in teams]
    pc_pct = [pct(t, "pc") for t in teams]
    ps_pct = [pct(t, "ps") for t in teams]
    ps_left = [fg_pct[i] + pc_pct[i] for i in range(len(teams))]

    y = np.arange(len(teams))
    height = 0.62

    fig, ax = plt.subplots(figsize=(11, 7))
    ax.barh(y, fg_pct, height, label="Field Goal",       color=PALETTE["fg"],  zorder=3)
    ax.barh(y, pc_pct, height, left=fg_pct,             label="Penalty Corner", color=PALETTE["pc"], zorder=3)
    ax.barh(y, ps_pct, height, left=ps_left,             label="Penalty Stroke", color=PALETTE["ps"], zorder=3)

    ax.set_yticks(y)
    ax.set_yticklabels(teams, fontsize=10)
    ax.set_xlabel("% of goals")
    ax.set_xlim(0, 108)
    ax.set_title(f"Goal Type Breakdown by Team — {SEASON}")
    ax.legend(loc="lower right", frameon=True)

    # Raw total annotation outside bar
    for i, t in enumerate(teams):
        ax.text(101.5, i, f"n={totals[t]}", va="center", fontsize=8,
                color=PALETTE["subtext"])

    ax.grid(True, axis="x", color="#E0E0E0", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    _remove_top_right_spines(ax)
    _tick_off_y(ax)
    _tick_off_x(ax)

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
    bin_max = (max(max_min, 70) // 5 + 1) * 5
    bins = list(range(0, bin_max + 5, 5))

    fig, ax = plt.subplots(figsize=(13, 5))

    # Draw histogram manually so we can colour bars individually without outline mess
    counts, edges = np.histogram(minutes, bins=bins)
    bar_colours = [PALETTE["hist_late"] if edges[i] >= 60 else PALETTE["hist_main"]
                   for i in range(len(counts))]
    ax.bar(edges[:-1], counts, width=np.diff(edges), color=bar_colours,
           align="edge", edgecolor="#FAFAFA", linewidth=0.8, zorder=3)

    ax.set_xlabel("Minute", fontsize=11)
    ax.set_ylabel("Goals", fontsize=11)
    ax.set_title(f"Goals by Minute (5-min bins) — {SEASON}")

    # Vertical separator at 60 min
    ax.axvline(60, color=PALETTE["hist_late"], linewidth=1.2, linestyle="--", alpha=0.6)

    ax.set_xticks(bins)
    ax.set_xticklabels([str(b) for b in bins], rotation=45, ha="right", fontsize=8)
    ax.set_xlim(0, bins[-1])

    legend_patches = [
        mpatches.Patch(color=PALETTE["hist_main"], label="0–60 min"),
        mpatches.Patch(color=PALETTE["hist_late"], label="60+ min"),
    ]
    ax.legend(handles=legend_patches, frameon=True)

    ax.grid(True, axis="y", color="#E0E0E0", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    _remove_top_right_spines(ax)
    _tick_off_x(ax)
    # Turn off x-grid (y-grid only for histogram)
    ax.grid(False, axis="x")

    plt.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# 5. Discipline — cards per team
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
    totals = {t: cards[t]["green"] + cards[t]["yellow"] + cards[t]["red"] for t in cards}
    # ascending sort → invert_yaxis puts highest-total at top
    teams = sorted(cards.keys(), key=lambda t: totals[t])

    green_vals  = [cards[t]["green"]  for t in teams]
    yellow_vals = [cards[t]["yellow"] for t in teams]
    red_vals    = [cards[t]["red"]    for t in teams]
    yellow_left = green_vals
    red_left    = [green_vals[i] + yellow_vals[i] for i in range(len(teams))]

    y = np.arange(len(teams))
    height = 0.58

    fig, ax = plt.subplots(figsize=(11, 7))
    ax.barh(y, green_vals,  height, label="Green card",  color=PALETTE["green"],
            edgecolor="#FAFAFA", linewidth=0.6, zorder=3)
    ax.barh(y, yellow_vals, height, left=yellow_left, label="Yellow card", color=PALETTE["yellow"],
            edgecolor="#FAFAFA", linewidth=0.6, zorder=3)
    ax.barh(y, red_vals,    height, left=red_left,    label="Red card",    color=PALETTE["red"],
            edgecolor="#FAFAFA", linewidth=0.6, zorder=3)

    ax.set_yticks(y)
    ax.set_yticklabels(teams, fontsize=10)
    ax.set_xlabel("Cards")
    ax.set_title(f"Discipline — Cards per Team — {SEASON}")
    ax.legend(frameon=True)
    ax.invert_yaxis()

    max_total = max(totals.values()) if totals else 1
    for i, t in enumerate(teams):
        ax.text(totals[t] + 0.15, i, str(totals[t]), va="center", fontsize=9,
                color=PALETTE["subtext"], fontweight="bold")
    ax.set_xlim(0, max_total + 3)

    ax.grid(True, axis="x", color="#E0E0E0", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    _remove_top_right_spines(ax)
    _tick_off_y(ax)
    _tick_off_x(ax)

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
