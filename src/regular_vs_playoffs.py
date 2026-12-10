"""
Chart 4: is home-court advantage different in the playoffs?

Compares the home win % and home scoring margin in the regular season and
the playoffs, season by season and overall. Neutral-site games are left out,
so there are no 2019-20 playoff games (the whole postseason was in the bubble).

Saves figures/regular_vs_playoffs.csv and figures/regular_vs_playoffs.png
"""
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest, proportion_confint
from nba_db import query, TEXT_COLOR, style_axes

REGULAR_COLOR = "#9aa5b1"   # gray: the regular season is the reference
PLAYOFF_COLOR = "#6a4ce2"   # violet

games = query("""
    SELECT season, season_type,
           home_score > away_score AS home_win,
           home_score - away_score AS home_margin
    FROM games
    WHERE neutral_site = 0
""")

#per season

rows = []
for (season, season_type), g in games.groupby(["season", "season_type"]):
    wins, n = int(g["home_win"].sum()), len(g)
    low, high = proportion_confint(wins, n, method="wilson")   # 95% CI
    rows.append({"season": season, "season_type": season_type, "games": n,
                 "home_wins": wins, "home_win_pct": round(wins / n, 3),
                 "ci_low": round(low, 3), "ci_high": round(high, 3),
                 "avg_home_margin": round(g["home_margin"].mean(), 2)})

#all seasons together

for season_type, g in games.groupby("season_type"):
    wins, n = int(g["home_win"].sum()), len(g)
    low, high = proportion_confint(wins, n, method="wilson")
    rows.append({"season": "All", "season_type": season_type, "games": n,
                 "home_wins": wins, "home_win_pct": round(wins / n, 3),
                 "ci_low": round(low, 3), "ci_high": round(high, 3),
                 "avg_home_margin": round(g["home_margin"].mean(), 2)})

results = pd.DataFrame(rows)
print(results.to_string(index=False))

# tests

reg = games[games["season_type"] == "Regular Season"]
po = games[games["season_type"] == "Playoffs"]

# Two-proportion z-test: is the playoff home win % different from the regular season's?
z, p_win = proportions_ztest([po["home_win"].sum(), reg["home_win"].sum()],
                             [len(po), len(reg)])
# Welch t-test on the home scoring margin
t, p_margin = stats.ttest_ind(po["home_margin"], reg["home_margin"], equal_var=False)

print(f"\nHome win %: playoffs {po['home_win'].mean():.3f} vs regular season "
      f"{reg['home_win'].mean():.3f}  (two-proportion z = {z:.2f}, p = {p_win:.3f})")
print(f"Home margin: playoffs {po['home_margin'].mean():+.2f} vs regular season "
      f"{reg['home_margin'].mean():+.2f} pts  (Welch t = {t:.2f}, p = {p_margin:.3f})")

os.makedirs("figures", exist_ok=True)
results.to_csv("figures/regular_vs_playoffs.csv", index=False)
pd.DataFrame([
    {"test": "home win % (two-proportion z-test)", "playoffs": po["home_win"].mean(),
     "regular_season": reg["home_win"].mean(), "statistic": z, "p_value": p_win},
    {"test": "home margin (Welch t-test)", "playoffs": po["home_margin"].mean(),
     "regular_season": reg["home_margin"].mean(), "statistic": t, "p_value": p_margin},
]).to_csv("figures/regular_vs_playoffs_tests.csv", index=False)

# chart
# Dots with 95% CI whiskers. Playoff samples are small so their whiskers are wide; the "All" column pools every season.

labels = sorted(results["season"].unique(), key=lambda s: (s == "All", s))
x = np.arange(len(labels))
offset = 0.15

fig, ax = plt.subplots(figsize=(9, 4.8))
for season_type, color, dx in [("Regular Season", REGULAR_COLOR, -offset),
                               ("Playoffs", PLAYOFF_COLOR, offset)]:
    r = results[results["season_type"] == season_type].set_index("season").reindex(labels)
    pct = r["home_win_pct"] * 100
    err = [(r["home_win_pct"] - r["ci_low"]) * 100, (r["ci_high"] - r["home_win_pct"]) * 100]
    ax.errorbar(x + dx, pct, yerr=err, fmt="o", markersize=8, color=color,
                elinewidth=1.5, capsize=0, label=season_type)

ax.axhline(50, color="gray", linestyle="--", linewidth=1)
ax.axvline(len(labels) - 1.5, color="#c2c2c2", linewidth=1)
if "2019-20" in labels:
    i = labels.index("2019-20")
    ax.text(i + offset, 36, "no playoff\nhome games\n(bubble)", ha="center",
            fontsize=8, color=TEXT_COLOR)
ax.set_xticks(x, labels)
ax.set_ylim(30, max(80, results["ci_high"].max() * 100 + 3))
ax.set_ylabel("Home win %")
ax.set_title("Home win % in the regular season vs the playoffs (95% CI)")
ax.legend(frameon=False, loc="upper left")
style_axes(ax)
plt.tight_layout()
plt.savefig("figures/regular_vs_playoffs.png", dpi=150)
print("Saved chart to figures/regular_vs_playoffs.png")
