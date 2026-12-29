"""
Applied Analytics Club - Seattle Sports & the Local Economy
Sub-topic: How Seattle sports events affect hotel and housing prices

Run (in this folder):
    pip3 install matplotlib numpy
    python3 fetch_data.py               # downloads Zillow + Census data into ./data/
    python3 seattle_sports_lodging.py   # makes all charts in ./charts/

Two kinds of data:
  A) HOTELS - event-level numbers typed in from published reports (Engine,
     CoStar/STR, Visit Seattle, Washington Research Council). See SOURCES.
  B) HOUSING - full monthly Zillow data for every Seattle ZIP code
     (home values 2000-2026, rents 2015-2026) + Census ZIP locations,
     created by fetch_data.py.

Where a value is *derived* (e.g. a baseline price back-calculated from a
reported % change) the code shows the math.
"""

import csv
import datetime as dt
import os
from collections import defaultdict

import matplotlib.pyplot as plt
import numpy as np

OUT_DIR = "charts"
DATA_DIR = "data"
os.makedirs(OUT_DIR, exist_ok=True)

# ---------------------------------------------------------------- style ----
NAVY = "#1f3a5f"      # main series
GREEN = "#4c9a2a"     # highlight
GREY = "#b8bec6"      # baseline / context
ORANGE = "#d9822b"    # second highlight
PURPLE = "#7b5ea7"    # third highlight
RED = "#c0392b"       # negative change
plt.rcParams.update({
    "figure.dpi": 120,
    "savefig.dpi": 200,      # sharp enough for full-screen slides
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.titlesize": 12,
})


def footnote(fig, text):
    fig.text(0.01, 0.01, text, fontsize=7.5, color="#555", ha="left", va="bottom")


def save(fig, name, note, bottom=0.05):
    footnote(fig, note)
    fig.tight_layout(rect=(0, bottom, 1, 1))
    fig.savefig(f"{OUT_DIR}/{name}")
    plt.close(fig)


# ============================================================ A) HOTEL DATA ==

# 1) Engine: hotel prices within 5 miles of Lumen Field, 2025-26 season.
#    (opponent, date, night_before_$, night_before_%, night_of_$, night_of_%)
#    % = change vs. median price of the same weekday on non-game weeks.
SEAHAWKS_GAMES = [
    ("49ers",        "Sep 7",  430,  1, 414, 25),
    ("Saints",       "Sep 21", 395, 19, 306, -2),
    ("Buccaneers",   "Oct 5",  388, 34, 321, 17),
    ("Texans (MNF)", "Oct 20", 282, 19, 307, 11),
    ("Cardinals",    "Nov 9",  273, 20, 246, 11),
    ("Vikings*",     "Nov 30", 214,  1, 204,  2),   # Thanksgiving week
    ("Colts",        "Dec 14", 211,  2, 200,  6),
    ("Rams (TNF)",   "Dec 18", 198, -5, 216,  6),
    ("49ers (Div.)", "Jan 17", 232, 18, 246, 24),   # playoff
    ("Rams (Conf.)", "Jan 25", 245, 26, 228, 10),   # playoff
]
SEA_SUMMARY = {
    "night_before_pct": 19, "night_before_usd": 45,
    "game_night_pct": 11, "game_night_usd": 23,
    "nfl_avg_night_before_pct": 11, "rank_night_before": 12,
}

# 2) Engine: game-night hotel price change for every NFL market (%).
NFL_GAME_NIGHT = {
    "Packers": 149, "Steelers": 91, "Vikings": 42, "Bills": 38, "Cowboys": 36,
    "Chiefs": 36, "Broncos": 35, "Browns": 34, "Buccaneers": 25,
    "Panthers": 23, "Lions": 20, "Bengals": 17, "Saints": 16, "Giants": 16,
    "Colts": 14, "Seahawks": 11, "Cardinals": 10, "Falcons": 10, "Eagles": 9,
    "49ers": 6, "Ravens": 5, "Texans": 4, "Dolphins": 3, "Jaguars": 3,
    "Chargers": 0, "Rams": -3, "Bears": -6, "Raiders": -7, "Commanders": -8,
    "Jets": -10, "Titans": -11, "Patriots": -12,
}

# 3) Washington Research Council / Visit Seattle (Jan 2015).
OCCUPANCY_PLAYOFF = {"Typical January\nweekend": 55, "Seahawks home\nplayoff weekend": 90}
OCC_RANGE_TYPICAL = (50, 60)
PLAYOFF_EXTRA_SPEND_M = 6

# 4) CoStar: Seattle hotels on 2026 FIFA World Cup match days vs same date 2025.
#    2025 values are DERIVED from the reported 2026 value and % change.
WORLD_CUP = [
    # label, occ_2026, occ_chg_pct, adr_2026, adr_chg_pct
    ("Jun 15, 2026\nmatch day", 74.8, -9.8, 244.67, 15.0),
    ("Jun 19, 2026\nUSA vs Australia", 84.1, 3.0, 340.28, 64.3),
]

# 5) Visit Seattle (STR data): Seattle annual hotel performance.
ANNUAL = {  # year: (occupancy %, ADR $)
    2019: (79.8, 209.89), 2020: (24.8, 137.25), 2021: (43.0, 155.60),
    2022: (64.5, 209.68), 2023: (68.8, 233.72), 2024: (72.8, 236.95),
}

# 6) Hotel occupancy during big Seattle sports moments (different sources -
#    "downtown" and "market-wide" figures are labelled).
EVENT_OCCUPANCY = [
    # label, occupancy %, kind
    ("Typical January weekend (market)", 55.0, "base"),
    ("World Cup match, Jun 15 2026 (market)", 74.8, "event"),
    ("World Cup USA-AUS, Jun 19 2026 (market)", 84.1, "event"),
    ("July 2025 avg: 13 Mariners + 4 Storm games\n+ concerts (downtown)", 89.2, "month"),
    ("Seahawks home playoffs, Jan 2014 (market)", 90.0, "event"),
    ("MLB All-Star Game, Jul 11 2023 (downtown)", 95.3, "event"),
    ("MLB All-Star Week, Jul 10 2023 (downtown)", 95.8, "event"),
]

# 7) Estimated economic impact of sports events in Seattle / King County ($M).
ECON_IMPACT = [
    # label, $ millions, kind
    ("Seahawks playoffs, Jan 2015\n(extra visitor spending)", 6, "actual"),
    ("MLB All-Star Week 2023\n(Visit Seattle projection)", 50, "projection"),
    ("World Cup 2026\nforecast (Mar 2026)", 846, "projection"),
    ("World Cup 2026\nforecast (Dec 2024)", 929, "projection"),
    ("World Cup 2026\nfinal estimate", 889, "actual"),
]
WORLD_CUP_TAX_M, WORLD_CUP_JOBS = 109, 20000


# ========================================================== B) HOUSING DATA ==

def load_series(filename):
    """data/<file>.csv (date, region, value) -> {region: (dates[], values[])}"""
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        raise SystemExit(f"Missing {path}. Run `python3 fetch_data.py` first.")
    tmp = defaultdict(list)
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            tmp[r["region"]].append((dt.date.fromisoformat(r["date"]), float(r["value"])))
    return {k: (np.array([d for d, _ in v]), np.array([x for _, x in v]))
            for k, v in tmp.items()}


def value_at(series, date_str):
    dates, vals = series
    d = dt.date.fromisoformat(date_str)
    idx = np.where(dates == d)[0]
    return float(vals[idx[0]]) if len(idx) else None


def pct_change(series, start, end):
    a, b = value_at(series, start), value_at(series, end)
    return None if a is None or b is None else (b / a - 1) * 100


HOME = load_series("seattle_home_values_monthly.csv")
RENT = load_series("seattle_rents_monthly.csv")
with open(os.path.join(DATA_DIR, "seattle_zip_locations.csv"), newline="") as _f:
    ZIP_LOC = {r["zip"]: r for r in csv.DictReader(_f)}
LATEST = str(HOME["Seattle"][0][-1])          # most recent month in the data

STADIUM_ZIPS = {   # zip: (label, colour)
    "98134": ("98134 SoDo (Lumen Field, T-Mobile Park)", GREEN),
    "98104": ("98104 Pioneer Sq (next to stadiums)", ORANGE),
    "98109": ("98109 Uptown (Climate Pledge Arena)", PURPLE),
}
EVENTS = [  # date, short label
    ("2002-07-31", "Seahawks Stadium\n(Lumen Field) opens"),
    ("2014-02-28", "Seahawks win\nSuper Bowl XLVIII"),
    ("2020-03-31", "COVID-19"),
    ("2021-10-31", "Climate Pledge\nArena opens"),
    ("2026-06-30", "World Cup\nin Seattle"),
]


def mark_events(ax, start_year=2000, y_frac=0.98):
    shown = [(d, l) for d, l in EVENTS if dt.date.fromisoformat(d).year >= start_year]
    for i, (d, label) in enumerate(shown):
        date = dt.date.fromisoformat(d)
        y_pos = y_frac - (0.09 if i % 2 else 0)   # stagger so labels never collide
        ax.axvline(date, color="#999", ls=":", lw=1, zorder=0)
        lo, hi = ax.get_ylim()
        ax.text(date, lo + (hi - lo) * y_pos, label, fontsize=7, color="#555",
                ha="center", va="top",
                bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))


# ============================================================ HOTEL CHARTS ==

def chart_seahawks_games(ax=None):
    """Game-night hotel price vs. the normal-night baseline for every home game."""
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(11, 5.2))

    labels = [f"{opp}\n{date}" for opp, date, *_ in SEAHAWKS_GAMES]
    game_night = np.array([g[4] for g in SEAHAWKS_GAMES])
    pct = np.array([g[5] for g in SEAHAWKS_GAMES])
    baseline = game_night / (1 + pct / 100)     # back out the normal-night price

    x = np.arange(len(labels))
    w = 0.38
    ax.bar(x - w / 2, baseline, w, color=GREY, label="Normal night (same weekday)")
    ax.bar(x + w / 2, game_night, w, color=NAVY, label="Seahawks game night")
    for xi, gn, p in zip(x, game_night, pct):
        ax.text(xi + w / 2, gn + 6, f"{p:+d}%", ha="center", fontsize=8.5,
                color=GREEN if p > 0 else RED, fontweight="bold")

    ax.set_ylim(0, 480)
    ax.axvspan(7.5, 9.5, color=GREEN, alpha=0.07, zorder=0)
    ax.text(8.5, 470, "PLAYOFFS", ha="center", va="top",
            fontsize=8, color=GREEN, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("Avg. nightly hotel price (USD, all-in)")
    ax.set_title("Hotels near Lumen Field cost more on Seahawks game nights (2025-26)")
    ax.legend(frameon=False, loc="upper center", ncol=2)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:,.0f}"))

    if standalone:
        save(fig, "01_seahawks_game_nights.png",
             "Source: Engine, NFL hotel prices - Seattle Seahawks (hotels within 5 mi of Lumen "
             "Field, Sep 2025-Feb 2026). *Thanksgiving week. Baseline = game-night price / "
             "(1 + % change).")


def chart_night_before_vs_game_night(ax=None):
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(7, 4.5))

    cats = ["Night before\ngame", "Game night"]
    pct = [SEA_SUMMARY["night_before_pct"], SEA_SUMMARY["game_night_pct"]]
    usd = [SEA_SUMMARY["night_before_usd"], SEA_SUMMARY["game_night_usd"]]
    bars = ax.bar(cats, pct, color=[GREEN, NAVY], width=0.55)
    for b, p, u in zip(bars, pct, usd):
        ax.text(b.get_x() + b.get_width() / 2, p + 0.6, f"+{p}%\n(+${u}/night)",
                ha="center", fontweight="bold")
    ax.axhline(SEA_SUMMARY["nfl_avg_night_before_pct"], color="#777", ls="--", lw=1)
    ax.text(0.5, SEA_SUMMARY["nfl_avg_night_before_pct"] + 0.4,
            "NFL avg, night before\n(+11%)", fontsize=8, color="#555", ha="center")
    ax.set_ylim(0, 25)
    ax.set_ylabel("Price increase vs. normal night (%)")
    ax.set_title("Visitors arrive the night before:\nSeattle ranks 12th of 32 NFL markets")

    if standalone:
        save(fig, "02_night_before_vs_game_night.png",
             "Source: Engine (median of 2025 regular-season home games; normal-night baseline "
             "about $253).")


def chart_nfl_comparison(ax=None):
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(7, 9))

    items = sorted(NFL_GAME_NIGHT.items(), key=lambda kv: kv[1])
    names = [k for k, _ in items]
    vals = [v for _, v in items]
    colors = [GREEN if n == "Seahawks" else (GREY if v >= 0 else "#e3b3ad") for n, v in items]
    ax.barh(names, vals, color=colors)
    ax.axvline(0, color="#333", lw=0.8)
    i = names.index("Seahawks")
    ax.text(vals[i] + 2, i, f"Seattle +{vals[i]}%", va="center", color=GREEN, fontweight="bold")
    ax.tick_params(axis="y", labelsize=8)
    ax.set_xlabel("Game-night hotel price change vs. normal night (%)")
    ax.set_title("Game-night hotel price change, all NFL markets")

    if standalone:
        save(fig, "03_nfl_market_comparison.png",
             "Source: Engine NFL hotel prices study, 2025-26 season.", bottom=0.03)


def chart_playoff_occupancy(ax=None):
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(6.5, 4.5))

    cats = list(OCCUPANCY_PLAYOFF.keys())
    vals = list(OCCUPANCY_PLAYOFF.values())
    ax.bar(cats, vals, color=[GREY, NAVY], width=0.55)
    lo, hi = OCC_RANGE_TYPICAL
    ax.errorbar(0, 55, yerr=[[55 - lo], [hi - 55]], color="#444", capsize=6)
    ax.text(0, hi + 3, f"{lo}-{hi}%", ha="center", fontweight="bold")
    ax.text(1, vals[1] + 3, "90%+", ha="center", fontweight="bold", color=NAVY)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Hotel occupancy (%)")
    ax.set_title(f"Seahawks playoff games fill January hotels\n"
                 f"(about ${PLAYOFF_EXTRA_SPEND_M}M extra visitor spending, Jan 2015)")

    if standalone:
        save(fig, "04_playoff_occupancy.png",
             "Source: Washington Research Council, citing Visit Seattle (Jan 15, 2015).")


def chart_world_cup(ax_rate=None, ax_occ=None):
    standalone = ax_rate is None
    if standalone:
        fig, (ax_rate, ax_occ) = plt.subplots(1, 2, figsize=(11, 4.6))

    labels = [w[0] for w in WORLD_CUP]
    adr26 = np.array([w[3] for w in WORLD_CUP])
    adr25 = adr26 / (1 + np.array([w[4] for w in WORLD_CUP]) / 100)
    occ26 = np.array([w[1] for w in WORLD_CUP])
    occ25 = occ26 / (1 + np.array([w[2] for w in WORLD_CUP]) / 100)

    x = np.arange(len(labels))
    w = 0.36
    for ax, v25, v26, chg, fmt, title in [
        (ax_rate, adr25, adr26, [r[4] for r in WORLD_CUP], "${:,.0f}",
         "World Cup: room rates up as much as 64%"),
        (ax_occ, occ25, occ26, [r[2] for r in WORLD_CUP], "{:.1f}%",
         "World Cup: occupancy flat or down"),
    ]:
        ax.bar(x - w / 2, v25, w, color=GREY, label="Same date, 2025")
        ax.bar(x + w / 2, v26, w, color=NAVY, label="Match day, 2026")
        for xi, val, c in zip(x, v26, chg):
            ax.text(xi + w / 2, val * 1.02, f"{fmt.format(val)}\n({c:+.1f}%)",
                    ha="center", fontsize=8.5, fontweight="bold",
                    color=GREEN if c > 0 else RED)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=9)
        ax.set_title(title)
        ax.set_ylim(0, max(v26.max(), v25.max()) * 1.25)
    ax_rate.legend(frameon=False, loc="upper left", fontsize=8)

    if standalone:
        fig.suptitle("FIFA World Cup 2026 in Seattle: hotels raised prices more than they "
                     "gained guests", fontweight="bold")
        footnote(fig, "Source: CoStar / STR via news coverage (July 2026). 2025 values are "
                      "derived from the reported 2026 value and % change.")
        fig.tight_layout(rect=(0, 0.04, 1, 0.95))
        fig.savefig(f"{OUT_DIR}/05_world_cup_2026.png")
        plt.close(fig)


def chart_annual_context(ax=None):
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(8, 4.6))

    years = list(ANNUAL.keys())
    occ = [ANNUAL[y][0] for y in years]
    adr = [ANNUAL[y][1] for y in years]

    ax.plot(years, adr, marker="o", color=NAVY, lw=2.2, label="Avg. daily rate ($)")
    for y, a in zip(years, adr):
        ax.text(y, a + 6, f"${a:.0f}", ha="center", fontsize=8, color=NAVY)
    ax.set_ylabel("Average daily rate (USD)", color=NAVY)
    ax.set_ylim(100, 280)

    ax2 = ax.twinx()
    ax2.bar(years, occ, color=GREY, alpha=0.55, width=0.55, label="Occupancy (%)")
    ax2.set_ylabel("Occupancy (%)", color="#666")
    ax2.set_ylim(0, 100)
    ax2.spines["top"].set_visible(False)
    ax.set_zorder(ax2.get_zorder() + 1)
    ax.patch.set_visible(False)
    ax.set_title("Context: Seattle room rates beat 2019 levels by 2023,\n"
                 "even though occupancy is still lower")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, frameon=False, loc="lower right", fontsize=8)

    if standalone:
        save(fig, "06_seattle_hotel_annual.png",
             "Source: Visit Seattle (STR data), annual Seattle hotel performance 2019-2024.")


def chart_event_occupancy(ax=None):
    """Big sports moments vs. a normal slow-season weekend."""
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(9, 5))

    labels = [e[0] for e in EVENT_OCCUPANCY]
    vals = [e[1] for e in EVENT_OCCUPANCY]
    colors = [GREY if k == "base" else (ORANGE if k == "month" else NAVY)
              for _, _, k in EVENT_OCCUPANCY]
    y = np.arange(len(labels))
    ax.barh(y, vals, color=colors)
    for yi, v in zip(y, vals):
        ax.text(v + 1, yi, f"{v:.1f}%", va="center", fontsize=8.5, fontweight="bold")
    ax.axvline(EVENT_OCCUPANCY[0][1], color="#777", ls="--", lw=1)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlim(0, 108)
    ax.set_xlabel("Hotel occupancy (%)")
    ax.set_title("Big sports moments push Seattle hotels toward 90%+ full")

    if standalone:
        save(fig, "07_event_hotel_occupancy.png",
             "Sources: Visit Seattle (All-Star Week 2023; July 2025 via KIRO 7), Washington Research "
             "Council (2014-15 playoffs), CoStar/STR (World Cup 2026).\n"
             "Orange = whole-month average. 'Downtown' and 'market' figures cover different "
             "hotel areas.", bottom=0.08)


def chart_econ_impact(ax=None):
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(9, 4.8))

    labels = [e[0] for e in ECON_IMPACT]
    vals = [e[1] for e in ECON_IMPACT]
    kinds = [e[2] for e in ECON_IMPACT]
    y = np.arange(len(labels))
    ax.barh(y, vals, color=[NAVY if k == "actual" else "white" for k in kinds],
            edgecolor=NAVY, hatch=None, linewidth=1.4)
    for yi, v in zip(y, vals):
        ax.text(v * 1.12, yi, f"\\${v:,}M", va="center", fontweight="bold", fontsize=9)
    ax.set_xscale("log")
    ax.set_xlim(3, 5000)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("Estimated economic impact, $ millions (log scale)")
    ax.set_title(f"World Cup 2026: ~\\${ECON_IMPACT[-1][1]}M impact, \\${WORLD_CUP_TAX_M}M in "
                 f"taxes, ~{WORLD_CUP_JOBS:,} jobs")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(fc=NAVY, ec=NAVY, label="Reported / final estimate"),
                       Patch(fc="white", ec=NAVY, label="Forecast / projection")],
              frameon=False, fontsize=8, loc="lower right")

    if standalone:
        save(fig, "08_economic_impact.png",
             "Sources: Visit Seattle (World Cup report via KIRO 7, 2026; All-Star projection "
             "2023), Washington Research Council (2015).\n"
             "These are promoter estimates; independent economists usually find smaller net "
             "gains.", bottom=0.08)


# ========================================================== HOUSING CHARTS ==

def chart_home_values(ax=None):
    """26 years of home values: stadium ZIPs vs. the whole city."""
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(11, 5.5))

    d, v = HOME["Seattle"]
    ax.plot(d, v / 1000, color=NAVY, lw=2.6, label="Seattle citywide")
    for z, (label, color) in STADIUM_ZIPS.items():
        d, v = HOME[z]
        ax.plot(d, v / 1000, color=color, lw=1.6, label=label)
    ax.set_ylim(0, 1050)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"${x:,.0f}K"))
    ax.set_ylabel("Typical home value (Zillow ZHVI)")
    ax.set_title("Home values near the stadiums have NOT kept up with the rest of Seattle")
    mark_events(ax)
    ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(0.0, 0.62))

    if standalone:
        save(fig, "09_home_values_2000_2026.png",
             f"Source: Zillow Home Value Index (all homes, mid-tier, seasonally adjusted), "
             f"monthly 2000-{LATEST[:7]}. Stadium ZIPs are mostly condos, which lagged "
             f"citywide after 2018.")


def chart_rents(ax=None):
    """Rent index since Jan 2019 (=100) - stadium ZIPs vs. the city."""
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(11, 5.2))

    base = "2019-01-31"
    for region, label, color, lw in [
        ("98101", "98101 Downtown core", GREY, 1.6),
        ("Seattle", "Seattle citywide", NAVY, 2.6),
        ("98104", STADIUM_ZIPS["98104"][0], ORANGE, 1.6),
        ("98109", STADIUM_ZIPS["98109"][0], PURPLE, 1.6),
    ]:
        d, v = RENT[region]
        b = value_at(RENT[region], base)
        keep = d >= dt.date.fromisoformat(base)
        ax.plot(d[keep], v[keep] / b * 100, color=color, lw=lw, label=label)
        if region == "98101":
            continue                      # end label would sit on top of Seattle's
        ax.text(d[-1], v[-1] / b * 100, f" {v[-1] / b * 100 - 100:+.0f}%", color=color,
                va="center", fontsize=8.5, fontweight="bold")
    ax.axhline(100, color="#333", lw=0.8)
    ax.set_ylim(75, 130)
    ax.set_ylabel("Rent index (Jan 2019 = 100)")
    ax.set_title("Pioneer Square rents (next to the stadiums) barely grew since 2019")
    mark_events(ax, start_year=2019)
    ax.legend(frameon=False, fontsize=8, loc="lower left")

    if standalone:
        save(fig, "10_rents_since_2019.png",
             f"Source: Zillow Observed Rent Index (ZORI, all homes), monthly Jan 2019-"
             f"{LATEST[:7]}. SoDo (98134) has too few rentals for a Zillow rent index.")


def chart_distance_scatter(ax=None):
    """Every Seattle ZIP: distance to Lumen Field vs. 10-year home value growth."""
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(9, 5.8))

    start = f"{int(LATEST[:4]) - 10}{LATEST[4:]}"
    pts = []
    for z, r in ZIP_LOC.items():
        if z in HOME:
            g = pct_change(HOME[z], start, LATEST)
            if g is not None:
                pts.append((float(r["miles_to_lumen_field"]), g, z))
    x = np.array([p[0] for p in pts])
    y = np.array([p[1] for p in pts])
    slope, intercept = np.polyfit(x, y, 1)
    r = np.corrcoef(x, y)[0, 1]
    city = pct_change(HOME["Seattle"], start, LATEST)

    for xi, yi, z in pts:
        color = STADIUM_ZIPS[z][1] if z in STADIUM_ZIPS else GREY
        ax.scatter(xi, yi, s=70 if z in STADIUM_ZIPS else 40, color=color,
                   edgecolor="white", zorder=3)
        ax.annotate(z, (xi, yi), xytext=(4, 3), textcoords="offset points", fontsize=7,
                    color="#333" if z in STADIUM_ZIPS else "#888")
    xs = np.linspace(0, x.max() + 0.3, 50)
    ax.plot(xs, slope * xs + intercept, color=NAVY, lw=1.5, ls="--",
            label=f"Trend: +{slope:.1f} pts per mile farther away (r = {r:.2f})")
    ax.axhline(city, color=NAVY, lw=0.8, alpha=0.5)
    ax.text(x.max() + 0.2, city + 1.5, f"Seattle overall {city:+.0f}%", ha="right",
            fontsize=8, color=NAVY)
    ax.set_xlabel("Distance from Lumen Field (miles, ZIP center)")
    ax.set_ylabel(f"Home value change {start[:7]} to {LATEST[:7]} (%)")
    ax.set_title("Farther from the stadiums = MORE home value growth (last 10 years)")
    ax.legend(frameon=False, fontsize=8, loc="lower right")

    if standalone:
        save(fig, "11_distance_vs_growth.png",
             f"Sources: Zillow ZHVI by ZIP; US Census 2023 ZCTA Gazetteer (ZIP centers). "
             f"n = {len(pts)} Seattle ZIPs. Correlation, not cause: downtown ZIPs are\n"
             f"condo-heavy and were hit by remote work - a stadium 'premium' would have to "
             f"overcome that.", bottom=0.08)
    return slope, r, len(pts)


def chart_arena_before_after(ax=None):
    """Climate Pledge Arena (opened Oct 2021): 2 years before vs. 2 years after."""
    standalone = ax is None
    if standalone:
        fig, ax = plt.subplots(figsize=(8.5, 4.8))

    before, opening, after = "2019-10-31", "2021-10-31", "2023-10-31"
    groups = [("Rent\n2 yrs before", RENT, before, opening),
              ("Rent\n2 yrs after", RENT, opening, after),
              ("Home value\n2 yrs before", HOME, before, opening),
              ("Home value\n2 yrs after", HOME, opening, after)]
    x = np.arange(len(groups))
    w = 0.36
    for off, region, color, label in [(-w / 2, "98109", PURPLE, "98109 (arena ZIP)"),
                                      (w / 2, "Seattle", NAVY, "Seattle citywide")]:
        vals = [pct_change(src[region], a, b) for _, src, a, b in groups]
        ax.bar(x + off, vals, w, color=color, label=label)
        for xi, v in zip(x, vals):
            ax.text(xi + off, v + (0.4 if v >= 0 else -1.2), f"{v:+.1f}%", ha="center",
                    fontsize=8.5, fontweight="bold")
    ax.axhline(0, color="#333", lw=0.8)
    ax.set_ylim(-4, 18)
    ax.axvline(1.5, color="#ccc", lw=1)
    ax.set_xticks(x)
    ax.set_xticklabels([g[0] for g in groups], fontsize=9)
    ax.set_ylabel("% change over 2 years")
    ax.set_title("Climate Pledge Arena (Kraken) opened Oct 2021:\n"
                 "no visible rent or home-price boost nearby")
    ax.legend(frameon=False, fontsize=8, loc="upper right")

    if standalone:
        save(fig, "12_climate_pledge_before_after.png",
             "Source: Zillow ZORI and ZHVI. Before = Oct 2019-Oct 2021, after = Oct 2021-Oct "
             "2023. Comparing to the whole city removes citywide trends like COVID.")


# ============================================================== DASHBOARDS ==

def dashboard_hotels():
    fig = plt.figure(figsize=(18, 15))
    gs = fig.add_gridspec(3, 6, hspace=0.6, wspace=1.0, top=0.93)
    chart_seahawks_games(fig.add_subplot(gs[0, :4]))
    chart_night_before_vs_game_night(fig.add_subplot(gs[0, 4:]))
    chart_world_cup(fig.add_subplot(gs[1, :2]), fig.add_subplot(gs[1, 2:4]))
    chart_annual_context(fig.add_subplot(gs[1, 4:]))
    chart_event_occupancy(fig.add_subplot(gs[2, :3]))
    chart_econ_impact(fig.add_subplot(gs[2, 3:]))
    fig.suptitle("Seattle Sports & HOTELS: big events = higher room prices "
                 "- Applied Analytics Club", fontsize=17, fontweight="bold", y=0.985)
    footnote(fig, "Sources: Engine (2025-26 NFL hotel study), CoStar/STR (World Cup 2026), "
                  "Visit Seattle, Washington Research Council, KIRO 7. See script for details.")
    fig.savefig(f"{OUT_DIR}/00a_dashboard_hotels.png", bbox_inches="tight")
    plt.close(fig)


def dashboard_housing():
    fig = plt.figure(figsize=(18, 12))
    gs = fig.add_gridspec(2, 2, hspace=0.35, wspace=0.18, top=0.92)
    chart_home_values(fig.add_subplot(gs[0, 0]))
    chart_rents(fig.add_subplot(gs[0, 1]))
    chart_distance_scatter(fig.add_subplot(gs[1, 0]))
    chart_arena_before_after(fig.add_subplot(gs[1, 1]))
    fig.suptitle("Seattle Sports & HOUSING: no sign that stadiums raise nearby home prices "
                 "- Applied Analytics Club", fontsize=17, fontweight="bold", y=0.985)
    footnote(fig, f"Sources: Zillow ZHVI (2000-{LATEST[:7]}) and ZORI (2015-{LATEST[:7]}) by ZIP, "
                  "US Census ZCTA Gazetteer. Created with fetch_data.py.")
    fig.savefig(f"{OUT_DIR}/00b_dashboard_housing.png", bbox_inches="tight")
    plt.close(fig)


# ================================================================= SUMMARY ==

def print_key_stats(slope, r, n):
    gn = [g[5] for g in SEAHAWKS_GAMES if not g[0].endswith("*")]
    print("\nKEY FINDINGS - HOTELS (short-term, event-driven)")
    print("-" * 64)
    print(f"Seahawks: night-before hotel price +{SEA_SUMMARY['night_before_pct']}% "
          f"(+${SEA_SUMMARY['night_before_usd']}), game night "
          f"+{SEA_SUMMARY['game_night_pct']}% (+${SEA_SUMMARY['game_night_usd']})")
    print(f"  Biggest game-night jump: {max(gn)}%  |  mean across games: {np.mean(gn):.1f}%")
    for label, occ, occ_c, adr, adr_c in WORLD_CUP:
        print(f"World Cup {label.splitlines()[0]}: rate ${adr:.0f} ({adr_c:+.1f}%), "
              f"occupancy {occ}% ({occ_c:+.1f}%)")
    print(f"All-Star Week 2023: downtown occupancy 95.8%; World Cup 2026 impact "
          f"${ECON_IMPACT[-1][1]}M, ${WORLD_CUP_TAX_M}M taxes")

    print(f"\nKEY FINDINGS - HOUSING (long-term, Zillow through {LATEST[:7]})")
    print("-" * 64)
    for region in ["Seattle", *STADIUM_ZIPS]:
        g16 = pct_change(HOME[region], "2016-10-31", LATEST)
        rent = pct_change(RENT[region], "2019-01-31", LATEST) if region in RENT else None
        rent_s = f"{rent:+6.1f}%" if rent is not None else "   n/a"
        print(f"{region:8s} home value since Oct 2016 {g16:+6.1f}% | rent since Jan 2019 {rent_s}")
    print(f"Distance vs 10-yr growth: +{slope:.1f} pts per mile from Lumen Field, "
          f"r = {r:.2f}, n = {n} ZIPs")


SOURCES = """
SOURCES
Hotels
- Engine, "NFL hotel prices: Seattle Seahawks"
  https://engine.com/data/nfl-hotel-prices/seattle-seahawks
- Washington Research Council, "Seattle businesses win when the Seahawks do" (2015)
  https://researchcouncil.org/seattle-businesses-win-when-the-seahawks-do/
- CoStar, "One tournament, three very different stories for Seattle hotels" (2026)
  https://www.costar.com/article/1567921497/one-tournament-three-very-different-stories-for-seattle-hotels
- KIRO 7, "Seattle World Cup matches deliver $889 million impact" (2026)
  https://www.kiro7.com/news/local/seattle-world-cup-matches-deliver-889-million-impact-hospitality-results-are-mixed/COHZIP57YBDZHHSN4DFJXVOHBE/
- KIRO 7, "Downtown Seattle hotels break record with $126M revenue in July" (2025)
  https://www.kiro7.com/news/local/downtown-seattle-hotels-break-record-with-126m-revenue-july/2G5KHZ5HQ5EJPNRYHUW7LQOZYM/
- Visit Seattle, MLB All-Star Week projections / record visitor spending (2023)
  https://visitseattle.org/press/press-releases/mlb-all-star-week-economic-projections/
  https://visitseattle.org/press/press-releases/visit-seattle-celebrates-record-setting-8-2-billion-in-visitor-spending-at-annual-meeting/
- Visit Seattle, annual hotel performance (STR)
  https://visitseattle.org/press/press-releases/2025_summer_data/
Housing
- Zillow Research data - ZHVI and ZORI by ZIP and city: https://www.zillow.com/research/data/
- US Census 2023 ZCTA Gazetteer:
  https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html
Background
- UW Magazine, "Do pro sports pay off? Economists don't find much reason to cheer"
  https://magazine.washington.edu/do-pro-sports-pay-off-economists-dont-find-much-reason-to-cheer
"""

if __name__ == "__main__":
    for old in os.listdir(OUT_DIR):          # clear charts from earlier versions
        if old.endswith(".png"):
            os.remove(os.path.join(OUT_DIR, old))
    chart_seahawks_games()
    chart_night_before_vs_game_night()
    chart_nfl_comparison()
    chart_playoff_occupancy()
    chart_world_cup()
    chart_annual_context()
    chart_event_occupancy()
    chart_econ_impact()
    chart_home_values()
    chart_rents()
    stats = chart_distance_scatter()
    chart_arena_before_after()
    dashboard_hotels()
    dashboard_housing()
    print_key_stats(*stats)
    print(SOURCES)
    print(f"Saved {len(os.listdir(OUT_DIR))} charts to ./{OUT_DIR}/")
