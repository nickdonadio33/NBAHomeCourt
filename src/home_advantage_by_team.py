import os
import time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from nba_api.stats.endpoints import leaguegamefinder

SEASONS = ["2018-19", "2019-20", "2020-21", "2021-22",
           "2022-23", "2023-24", "2024-25"]
RAW_FILE = "data/raw/team_games_regular.csv"

# Get data from NBA.com (or load it from a saved CSV file if it already exists)
if os.path.exists(RAW_FILE):
    print("Loading saved data...")
    games = pd.read_csv(RAW_FILE)
else:
    parts = []
    for season in SEASONS:
        print("Downloading", season, "...")
        df = leaguegamefinder.LeagueGameFinder(
            season_nullable=season,
            season_type_nullable="Regular Season",
            league_id_nullable="00",
        ).get_data_frames()[0]
        df["SEASON"] = season
        parts.append(df)
        time.sleep(1)
    games = pd.concat(parts)
    os.makedirs("data/raw", exist_ok=True)
    games.to_csv(RAW_FILE, index=False)

# Remove bubble games
games["GAME_DATE"] = pd.to_datetime(games["GAME_DATE"])
bubble = (games["SEASON"] == "2019-20") & (games["GAME_DATE"] >= "2020-07-30")
games = games[~bubble]

games["HOME"] = games["MATCHUP"].str.contains("vs.", regex=False)
games["WIN"] = (games["WL"] == "W").astype(int)

# Home advantage by team, 2018-19 to 2024-25, bootstrap confidence intervals
rng = np.random.default_rng(42)   # fixed seed so results are repeatable
rows = []
for team, g in games.groupby("TEAM_ABBREVIATION"):
    home = g.loc[g["HOME"], "WIN"].to_numpy()
    away = g.loc[~g["HOME"], "WIN"].to_numpy()
    advantage = home.mean() - away.mean()

    boots = []
    for _ in range(2000):
        h = rng.choice(home, size=len(home), replace=True).mean()
        a = rng.choice(away, size=len(away), replace=True).mean()
        boots.append(h - a)
    low, high = np.percentile(boots, [2.5, 97.5])

    rows.append({"team": team, "home_games": len(home), "away_games": len(away),
                 "home_win_pct": round(home.mean(), 3),
                 "away_win_pct": round(away.mean(), 3),
                 "advantage": round(advantage, 3),
                 "ci_low": round(low, 3), "ci_high": round(high, 3)})

results = pd.DataFrame(rows).sort_values("advantage")
print(results.to_string(index=False))

os.makedirs("figures", exist_ok=True)
results.to_csv("figures/home_advantage_by_team.csv", index=False)

# ranked bar chart of home-court advantage by team, with 95% bootstrap confidence intervals
adv = results["advantage"] * 100
err_low = (results["advantage"] - results["ci_low"]) * 100
err_high = (results["ci_high"] - results["advantage"]) * 100

fig, ax = plt.subplots(figsize=(8, 9))
ax.barh(results["team"], adv, height=0.6, color="#2a6fdb",
        xerr=[err_low, err_high],
        error_kw={"ecolor": "gray", "elinewidth": 1, "capsize": 2})
ax.axvline(0, color="black", linewidth=1)
ax.set_title("Home-court advantage by team, 2018-19 to 2024-25\n"
             "(home win % minus away win %, with 95% bootstrap CI)")
ax.set_xlabel("Percentage points")
ax.grid(axis="x", alpha=0.3)
ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout()
plt.savefig("figures/home_advantage_by_team.png", dpi=150)
print("Saved chart to figures/home_advantage_by_team.png")