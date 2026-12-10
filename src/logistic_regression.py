"""
Research question 5: is home-court advantage still there after controlling
for team strength, rest and travel?

Model (one row per game, from the home team's side):

    P(home team wins) = logistic( b0 + b1*strength_diff + b2*rest_diff
                                  + b3*home_back_to_back + b4*away_back_to_back
                                  + b5*home_travel + b6*away_travel )

Every predictor is 0 for two evenly matched, equally rested teams with average
travel (strength and rest are differences; travel is centered on its average).
So the intercept b0 IS the home-court advantage once everything else is equal:
    logistic(b0) = chance the home team wins a game between two equal teams.

Predictors (all use only games played BEFORE this one):
    strength_diff      home minus away season-to-date net points per game
                       (points scored - points allowed), per 5 points
    rest_diff          home minus away days of rest (each capped at 3)
    *_back_to_back     1 if that team also played yesterday
    *_travel           thousands of miles since that team's last game, centered

Games where either team has played fewer than 10 games are left out
(their season averages are too noisy). Neutral-site games are left out.

Saves figures/logistic_regression.csv
"""
import os
import numpy as np
import pandas as pd
import statsmodels.api as sm
from nba_db import game_level_data

PREDICTORS = ["strength_diff", "rest_diff", "home_back_to_back", "away_back_to_back",
              "home_travel", "away_travel"]


def prepare(games, travel_means=None):
    df = pd.DataFrame({"home_win": games["home_win"]})
    df["strength_diff"] = (games["home_net_points"] - games["away_net_points"]) / 5
    df["rest_diff"] = games["home_rest_days"].clip(upper=3) - games["away_rest_days"].clip(upper=3)
    df["home_back_to_back"] = games["home_back_to_back"]
    df["away_back_to_back"] = games["away_back_to_back"]
    if travel_means is None:
        travel_means = (games["home_travel"].mean(), games["away_travel"].mean())
    df["home_travel"] = (games["home_travel"] - travel_means[0]) / 1000
    df["away_travel"] = (games["away_travel"] - travel_means[1]) / 1000
    return df, travel_means


def fit(df, label, predictors=PREDICTORS):
    X = sm.add_constant(df[predictors], has_constant="add")
    model = sm.Logit(df["home_win"], X).fit(disp=0)
    ci = model.conf_int()
    table = pd.DataFrame({
        "model": label,
        "variable": ["home_court (intercept)"] + predictors,
        "coef": model.params.values,
        "odds_ratio": np.exp(model.params.values),
        "or_ci_low": np.exp(ci[0].values),
        "or_ci_high": np.exp(ci[1].values),
        "p_value": model.pvalues.values,
    })
    b0, (lo, hi) = model.params["const"], ci.loc["const"]
    logistic = lambda v: 1 / (1 + np.exp(-v))
    print(f"\n=== {label}: {len(df)} games, raw home win % = {df['home_win'].mean():.3f}")
    print(table.drop(columns="model").round(4).to_string(index=False))
    print(f"Home team's chance to beat an equal team: {logistic(b0):.3f} "
          f"(95% CI {logistic(lo):.3f} to {logistic(hi):.3f}), "
          f"home odds ratio {np.exp(b0):.2f}, p = {model.pvalues['const']:.2g}")
    print(f"McFadden pseudo R^2 = {model.prsquared:.3f}")
    table["games"] = len(df)
    table["equal_teams_home_win_prob"] = logistic(b0)
    return table


regular, travel_means = prepare(game_level_data("Regular Season"))
tables = [fit(regular, "Regular season")]

# Same model on the playoffs (much smaller sample, so wider intervals).
# Playoff teams almost never play back-to-backs, so those two columns are dropped when they have no variation.

playoffs, _ = prepare(game_level_data("Playoffs"), travel_means)
keep = [c for c in PREDICTORS if playoffs[c].nunique() > 1]
if len(playoffs) > 50:
    tables.append(fit(playoffs, "Playoffs", keep))

os.makedirs("figures", exist_ok=True)
pd.concat(tables).to_csv("figures/logistic_regression.csv", index=False)
print("\nSaved figures/logistic_regression.csv")
