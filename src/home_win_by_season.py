import os
import time
import pandas as pd
import matplotlib.pyplot as plt
from nba_api.stats.endpoints import leaguegamefinder
from statsmodels.stats.proportion import proportions_ztest

# The 7 seasons from proposal
seasons = ["2018-19", "2019-20", "2020-21", "2021-22",
           "2022-23", "2023-24", "2024-25"]

rows = []
for season in seasons:
    print("Downloading", season, "...")
    games = leaguegamefinder.LeagueGameFinder(
        season_nullable=season,
        season_type_nullable="Regular Season",
        league_id_nullable="00",
    ).get_data_frames()[0]

    # Keep only the home-team rows
    home = games[games["MATCHUP"].str.contains("vs.", regex=False)]
    wins = (home["WL"] == "W").sum()
    n = len(home)

    # One-proportion z-test to see if the home win % is significantly greater than 50%
    z, p = proportions_ztest(wins, n, value=0.5, alternative="larger")

    rows.append({"season": season, "home_games": n, "home_wins": wins,
                 "home_win_pct": round(wins / n, 3),
                 "z": round(z, 2), "p_value": p})

    time.sleep(1)  # pause so NBA.com doesn't block for asking too fast

results = pd.DataFrame(rows)
print(results)

# Save the results table and the chart into a "figures" folder
os.makedirs("figures", exist_ok=True)
results.to_csv("figures/home_win_by_season.csv", index=False)

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(results["season"], results["home_win_pct"] * 100,
        marker="o", linewidth=2, color="#2a6fdb")
ax.axhline(50, color="gray", linestyle="--", linewidth=1)
ax.text(len(seasons) - 1, 50.3, "50% (no advantage)",
        ha="right", color="gray", fontsize=9)
ax.set_title("NBA home win % by season (regular season)")
ax.set_ylabel("Home win %")
ax.grid(axis="y", alpha=0.3)
ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout()
plt.savefig("figures/home_win_pct_by_season.png", dpi=150)
print("Saved chart to figures/home_win_pct_by_season.png")