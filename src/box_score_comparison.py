import os
import sys
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

RAW_FILE = "data/raw/team_games_regular.csv"
if not os.path.exists(RAW_FILE):
    sys.exit("Run src/home_advantage_by_team.py first to download the data.")

games = pd.read_csv(RAW_FILE)

# Remove the Orlando bubble games
games["GAME_DATE"] = pd.to_datetime(games["GAME_DATE"])
bubble = (games["SEASON"] == "2019-20") & (games["GAME_DATE"] >= "2020-07-30")
games = games[~bubble]

# Put the home team and away team of each game side by side in one row
home = games[games["MATCHUP"].str.contains("vs.", regex=False)]
away = games[games["MATCHUP"].str.contains("@", regex=False)]
paired = home.merge(away, on="GAME_ID", suffixes=("_home", "_away"))
print("Games paired:", len(paired))

# Compare the home and away averages for a few box score stats, using paired t-tests
STATS = {
    "FG_PCT":  ("Field goal %", 100),
    "FG3_PCT": ("3-point %", 100),
    "FTA":     ("Free throw attempts", 1),
    "REB":     ("Rebounds", 1),
    "TOV":     ("Turnovers", 1),
}

rows = []
for col, (label, scale) in STATS.items():
    h = paired[f"{col}_home"] * scale
    a = paired[f"{col}_away"] * scale
    t, p = stats.ttest_rel(h, a, nan_policy="omit")   # paired t-test
    rows.append({"stat": label,
                 "home_avg": round(h.mean(), 2),
                 "away_avg": round(a.mean(), 2),
                 "difference": round((h - a).mean(), 2),
                 "t": round(t, 2),
                 "p_value": p})

results = pd.DataFrame(rows)
print(results.to_string(index=False))

os.makedirs("figures", exist_ok=True)
results.to_csv("figures/box_score_home_vs_away.csv", index=False)

# One small chart per stat, because they're on different scales
fig, axes = plt.subplots(1, len(rows), figsize=(13, 3.6))
for ax, row in zip(axes, rows):
    vals = [row["home_avg"], row["away_avg"]]
    bars = ax.bar(["Home", "Away"], vals, width=0.6,
                  color=["#2a6fdb", "#9aa5b1"])
    ax.bar_label(bars, fmt="%.1f", padding=2, fontsize=9)
    ax.set_title(row["stat"], fontsize=10)
    ax.set_ylim(0, max(vals) * 1.15)
    ax.set_yticks([])
    ax.spines[["top", "right", "left"]].set_visible(False)

fig.suptitle("Home vs away averages per game, 2018-19 to 2024-25 (regular season)")
plt.tight_layout()
plt.savefig("figures/box_score_home_vs_away.png", dpi=150)
print("Saved chart to figures/box_score_home_vs_away.png")