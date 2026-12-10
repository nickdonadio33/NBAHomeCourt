import os
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from nba_db import query, HOME_COLOR, AWAY_COLOR, style_axes

# One row per regular season game with the home and away team's box score side by side.
# Neutral-site games are left out because neither team was home

paired = query("""
    SELECT h.field_goals_made * 1.0 / h.field_goals_attempted        AS FG_PCT_home,
           a.field_goals_made * 1.0 / a.field_goals_attempted        AS FG_PCT_away,
           h.three_pointers_made * 1.0 / h.three_pointers_attempted  AS FG3_PCT_home,
           a.three_pointers_made * 1.0 / a.three_pointers_attempted  AS FG3_PCT_away,
           h.free_throws_attempted AS FTA_home, a.free_throws_attempted AS FTA_away,
           h.rebounds              AS REB_home, a.rebounds              AS REB_away,
           h.turnovers             AS TOV_home, a.turnovers             AS TOV_away,
           h.personal_fouls        AS PF_home,  a.personal_fouls        AS PF_away
    FROM games g
    JOIN team_game_stats h ON h.game_id = g.game_id AND h.is_home = 1
    JOIN team_game_stats a ON a.game_id = g.game_id AND a.is_home = 0
    WHERE g.season_type = 'Regular Season' AND g.neutral_site = 0
""")
print("Games paired:", len(paired))

# Compare the home and away averages for a few box score stats, using paired t-tests

STATS = {
    "FG_PCT":  ("Field goal %", 100),
    "FG3_PCT": ("3-point %", 100),
    "FTA":     ("Free throw attempts", 1),
    "REB":     ("Rebounds", 1),
    "TOV":     ("Turnovers", 1),
    "PF":      ("Fouls committed", 1),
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

# One chart per stat because they're on different scales

fig, axes = plt.subplots(1, len(rows), figsize=(15, 3.6))
for ax, row in zip(axes, rows):
    vals = [row["home_avg"], row["away_avg"]]
    bars = ax.bar(["Home", "Away"], vals, width=0.6,
                  color=[HOME_COLOR, AWAY_COLOR])
    ax.bar_label(bars, fmt="%.1f", padding=2, fontsize=9)
    stars = "*" if row["p_value"] < 0.05 else "n.s."
    ax.set_title(f"{row['stat']} ({stars})", fontsize=10)
    ax.set_ylim(0, max(vals) * 1.15)
    ax.set_yticks([])
    style_axes(ax)
    ax.spines["left"].set_visible(False)
    ax.grid(False)

fig.suptitle("Home vs away averages per game, 2018-19 to 2024-25 (regular season)\n"
             "* = significant difference in a paired t-test (p < 0.05), n.s. = not significant",
             fontsize=10)
plt.tight_layout()
plt.savefig("figures/box_score_home_vs_away.png", dpi=150)
print("Saved chart to figures/box_score_home_vs_away.png")
