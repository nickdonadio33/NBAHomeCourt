import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from nba_db import query, HOME_COLOR, style_axes

# One row per team per regular season game, from the database
# Neutral-site games are left out because neither team was home

games = query("""
    SELECT t.abbreviation AS team, s.is_home, s.win
    FROM team_game_stats s
    JOIN games g ON g.game_id = s.game_id
    JOIN teams t ON t.team_id = s.team_id
    WHERE g.season_type = 'Regular Season' AND g.neutral_site = 0
""")

# Home advantage by team, 2018-19 to 2024-25, bootstrap confidence intervals

rng = np.random.default_rng(42)   # fixed seed so results are repeatable
rows = []
for team, g in games.groupby("team"):
    home = g.loc[g["is_home"] == 1, "win"].to_numpy()
    away = g.loc[g["is_home"] == 0, "win"].to_numpy()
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
                 "ci_low": round(low, 3), "ci_high": round(high, 3),
                 "significant": low > 0})

results = pd.DataFrame(rows).sort_values("advantage")
print(results.to_string(index=False))
print(f"\nTeams better at home: {(results['advantage'] > 0).sum()} of {len(results)}")
print(f"Significant (95% CI above 0): {results['significant'].sum()}")

os.makedirs("figures", exist_ok=True)
results.to_csv("figures/home_advantage_by_team.csv", index=False)

# ranked bar chart of home-court advantage by team, with 95% bootstrap confidence intervals

adv = results["advantage"] * 100
err_low = (results["advantage"] - results["ci_low"]) * 100
err_high = (results["ci_high"] - results["advantage"]) * 100

fig, ax = plt.subplots(figsize=(8, 9))
ax.barh(results["team"], adv, height=0.6, color=HOME_COLOR,
        xerr=[err_low, err_high],
        error_kw={"ecolor": "gray", "elinewidth": 1, "capsize": 2})
ax.axvline(0, color="black", linewidth=1)
ax.set_title("Home-court advantage by team, 2018-19 to 2024-25\n"
             "(home win % minus away win %, with 95% bootstrap CI)")
ax.set_xlabel("Percentage points")
style_axes(ax)
ax.grid(axis="y", visible=False)
ax.grid(axis="x", color="#e7e7e7", linewidth=0.8)
plt.tight_layout()
plt.savefig("figures/home_advantage_by_team.png", dpi=150)
print("Saved chart to figures/home_advantage_by_team.png")
