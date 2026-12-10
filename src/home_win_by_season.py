import os
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.stats.proportion import proportions_ztest
from nba_db import query, HOME_COLOR, TEXT_COLOR, style_axes

# Home wins per regular season, from the database
# Neutral-site games (2020 bubble, international games, NBA Cup in Las Vegas)are left out because neither team was home

games = query("""
    SELECT season,
           COUNT(*)                         AS home_games,
           SUM(home_score > away_score)     AS home_wins,
           AVG(home_score - away_score)     AS avg_home_margin
    FROM games
    WHERE season_type = 'Regular Season' AND neutral_site = 0
    GROUP BY season
    ORDER BY season
""")

rows = []
for r in games.itertuples():
    # One-proportion z-test to see if the home win % is significantly greater than 50%
    z, p = proportions_ztest(r.home_wins, r.home_games, value=0.5, alternative="larger")
    rows.append({"season": r.season, "home_games": r.home_games, "home_wins": r.home_wins,
                 "home_win_pct": round(r.home_wins / r.home_games, 3),
                 "avg_home_margin": round(r.avg_home_margin, 2),
                 "z": round(z, 2), "p_value": p})

# All seasons together
total_wins, total_games = games["home_wins"].sum(), games["home_games"].sum()
z, p = proportions_ztest(total_wins, total_games, value=0.5, alternative="larger")
rows.append({"season": "All", "home_games": total_games, "home_wins": total_wins,
             "home_win_pct": round(total_wins / total_games, 3),
             "avg_home_margin": round((games["avg_home_margin"] * games["home_games"]).sum() / total_games, 2),
             "z": round(z, 2), "p_value": p})

results = pd.DataFrame(rows)
print(results.to_string(index=False))

# Save the results table and the chart into figures folder
os.makedirs("figures", exist_ok=True)
results.to_csv("figures/home_win_by_season.csv", index=False)

seasons = results[results["season"] != "All"]
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(seasons["season"], seasons["home_win_pct"] * 100,
        marker="o", markersize=7, linewidth=2, color=HOME_COLOR)
ax.axhline(50, color="gray", linestyle="--", linewidth=1)
ax.text(len(seasons) - 1, 50.3, "50% (no advantage)",
        ha="right", color=TEXT_COLOR, fontsize=9)

# Label the empty arenas season
covid = seasons.index[seasons["season"] == "2020-21"]
if len(covid) == 1:
    i = list(seasons.index).index(covid[0])
    ax.annotate("mostly empty arenas", (i, seasons.loc[covid[0], "home_win_pct"] * 100),
                xytext=(0, -22), textcoords="offset points", ha="center",
                fontsize=9, color=TEXT_COLOR)

ax.set_ylim(48, 62)
ax.set_title("NBA home win % by season (regular season, neutral-site games excluded)")
ax.set_ylabel("Home win %")
style_axes(ax)
plt.tight_layout()
plt.savefig("figures/home_win_pct_by_season.png", dpi=150)
print("Saved chart to figures/home_win_pct_by_season.png")
