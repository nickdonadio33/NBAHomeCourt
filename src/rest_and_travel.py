"""
Chart 5: how do rest and travel relate to winning?

Left panel:  win % by days of rest before the game, at home and on the road.
Right panel: the away team's win % by how far it travelled to the game.
Regular season only, neutral-site games left out. Each point has a 95% CI.

These are raw comparisons. Rest, travel and team strength are mixed together
here; logistic_regression.py separates them.

Saves figures/rest_and_travel.csv, figures/rest_and_travel_tests.csv and
figures/rest_and_travel.png
"""
import os
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import chi2_contingency
from statsmodels.stats.proportion import proportion_confint
from nba_db import query, HOME_COLOR, AWAY_COLOR, style_axes

data = query("""
    SELECT s.is_home, s.win, f.rest_days, f.travel_distance
    FROM pregame_features f
    JOIN team_game_stats s ON s.game_id = f.game_id AND s.team_id = f.team_id
    JOIN games g           ON g.game_id = f.game_id
    WHERE g.season_type = 'Regular Season' AND g.neutral_site = 0
""")

REST_LABELS = ["0 (back-to-back)", "1", "2", "3+"]
data["rest"] = pd.cut(data["rest_days"], bins=[-1, 0, 1, 2, 1000], labels=REST_LABELS)
TRAVEL_LABELS = ["<500", "500-1000", "1000-1500", "1500+"]
data["travel"] = pd.cut(data["travel_distance"], bins=[-1, 500, 1000, 1500, 100000],
                        right=False, labels=TRAVEL_LABELS)


def win_table(df, group_cols):
    """Win %, game count and 95% Wilson CI for each group."""
    out = []
    for keys, g in df.groupby(group_cols, observed=True):
        wins, n = int(g["win"].sum()), len(g)
        low, high = proportion_confint(wins, n, method="wilson")
        keys = keys if isinstance(keys, tuple) else (keys,)
        out.append(dict(zip(group_cols, keys)) |
                    {"games": n, "win_pct": round(wins / n, 3),
                     "ci_low": round(low, 3), "ci_high": round(high, 3)})
    return pd.DataFrame(out)


rest = win_table(data.dropna(subset=["rest"]), ["is_home", "rest"])
away = data[(data["is_home"] == 0)].dropna(subset=["travel"])
travel = win_table(away, ["travel"])
print("Win % by rest days:\n", rest.to_string(index=False))
print("\nAway win % by travel distance:\n", travel.to_string(index=False))

# Chi-square tests: does win % depend on the rest or travel group at all?

tests = []
for name, df, col in [("rest days (home teams)", data[data["is_home"] == 1], "rest"),
                      ("rest days (away teams)", data[data["is_home"] == 0], "rest"),
                      ("travel distance (away teams)", away, "travel")]:
    chi2, p, dof, _ = chi2_contingency(pd.crosstab(df[col], df["win"]))
    tests.append({"test": name, "chi2": round(chi2, 2), "dof": dof, "p_value": p})
tests = pd.DataFrame(tests)
print("\nChi-square tests:\n", tests.to_string(index=False))

os.makedirs("figures", exist_ok=True)
pd.concat([rest.assign(panel="rest"), travel.assign(panel="travel (away teams)")]) \
    .to_csv("figures/rest_and_travel.csv", index=False)
tests.to_csv("figures/rest_and_travel_tests.csv", index=False)

# chart

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True,
                               gridspec_kw={"width_ratios": [1, 1]})

for is_home, color, label, dx in [(1, HOME_COLOR, "Home", -0.08), (0, AWAY_COLOR, "Away", 0.08)]:
    r = rest[rest["is_home"] == is_home].set_index("rest").reindex(REST_LABELS)
    x = [i + dx for i in range(len(REST_LABELS))]
    ax1.errorbar(x, r["win_pct"] * 100,
                 yerr=[(r["win_pct"] - r["ci_low"]) * 100, (r["ci_high"] - r["win_pct"]) * 100],
                 fmt="o-", markersize=8, linewidth=2, elinewidth=1.2, color=color, label=label)
ax1.set_xticks(range(len(REST_LABELS)), REST_LABELS)
ax1.set_xlabel("Days of rest before the game")
ax1.set_ylabel("Win %")
ax1.set_title("Win % by rest", fontsize=11)
ax1.legend(frameon=False)

t = travel.set_index("travel").reindex(TRAVEL_LABELS)
ax2.errorbar(range(len(TRAVEL_LABELS)), t["win_pct"] * 100,
             yerr=[(t["win_pct"] - t["ci_low"]) * 100, (t["ci_high"] - t["win_pct"]) * 100],
             fmt="o", markersize=8, elinewidth=1.2, color=AWAY_COLOR)
ax2.set_xticks(range(len(TRAVEL_LABELS)), TRAVEL_LABELS)
ax2.set_xlabel("Miles travelled since the last game")
ax2.set_title("Away team win % by travel", fontsize=11)

for ax in (ax1, ax2):
    ax.axhline(50, color="gray", linestyle="--", linewidth=1)
    style_axes(ax)

fig.suptitle("Rest, travel and winning, 2018-19 to 2024-25 regular season (95% CI, "
             "not adjusted for team strength)", fontsize=11)
plt.tight_layout()
plt.savefig("figures/rest_and_travel.png", dpi=150)
print("Saved chart to figures/rest_and_travel.png")
