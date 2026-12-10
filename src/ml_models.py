"""
ML models: how much does knowing who is at home help predict the winner?

Data: one row per regular season game (neutral-site games left out, and games
where either team has played fewer than 10 games). For each game one of the two
teams is picked at random as "team A" (fixed seed), and the models predict
whether team A wins. Picking at random means A is at home in about half the
games, so the model can learn how much being at home is worth.

Features (all from before the game, team A minus team B where it says diff):
    a_is_home, strength_diff (net points per game), win_pct_diff,
    a_rest, b_rest (capped at 3), a_back_to_back, b_back_to_back,
    a_travel, b_travel (miles since the last game)

Train on 2018-19 to 2023-24, test on 2024-25.
Models: logistic regression, decision tree, random forest, each trained
WITH and WITHOUT a_is_home. Baseline: always pick the home team.
Metrics: accuracy, ROC-AUC, log loss.

Saves figures/ml_results.csv, figures/ml_feature_importance.csv,
figures/ml_roc_curves.png and figures/ml_feature_importance.png
"""
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.inspection import permutation_importance
from sklearn.metrics import accuracy_score, roc_auc_score, log_loss, roc_curve
from nba_db import game_level_data, HOME_COLOR, style_axes

TEST_SEASON = "2024-25"
SEED = 42

# build the data

games = game_level_data("Regular Season")
rng = np.random.default_rng(SEED)
a_is_home = rng.random(len(games)) < 0.5     # True: team A = home team


def pick(home_col, away_col):
    """Team A's value: the home team's value when A is home, else the away team's."""
    return np.where(a_is_home, games[home_col], games[away_col])


data = pd.DataFrame({
    "season": games["season"],
    "a_is_home": a_is_home.astype(int),
    "strength_diff": pick("home_net_points", "away_net_points") - pick("away_net_points", "home_net_points"),
    "win_pct_diff": pick("home_win_pct", "away_win_pct") - pick("away_win_pct", "home_win_pct"),
    "a_rest": pick("home_rest_days", "away_rest_days").clip(max=3),
    "b_rest": pick("away_rest_days", "home_rest_days").clip(max=3),
    "a_back_to_back": pick("home_back_to_back", "away_back_to_back"),
    "b_back_to_back": pick("away_back_to_back", "home_back_to_back"),
    "a_travel": pick("home_travel", "away_travel"),
    "b_travel": pick("away_travel", "home_travel"),
    "a_win": np.where(a_is_home, games["home_win"], 1 - games["home_win"]),
})

FEATURES = [c for c in data.columns if c not in ("season", "a_win")]
train = data[data["season"] < TEST_SEASON]
test = data[data["season"] == TEST_SEASON]
if len(test) == 0:
    raise SystemExit(f"No {TEST_SEASON} games in the database.")
print(f"Training games: {len(train)} ({train['season'].min()} to {train['season'].max()}), "
      f"test games: {len(test)} ({TEST_SEASON})")

# models

MODELS = {
    "Logistic regression": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
    "Decision tree": lambda: DecisionTreeClassifier(max_depth=4, min_samples_leaf=50, random_state=SEED),
    "Random forest": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=20,
                                                    random_state=SEED, n_jobs=-1),
}

results, roc_data, fitted = [], {}, {}

# Baseline: always pick the home team. Its probability is the training home win rate.
home_rate = train.loc[train["a_is_home"] == 1, "a_win"].mean()
base_prob = np.where(test["a_is_home"] == 1, home_rate, 1 - home_rate)
results.append({"model": "Baseline: always pick home", "features": "a_is_home only",
                "accuracy": accuracy_score(test["a_win"], base_prob > 0.5),
                "roc_auc": roc_auc_score(test["a_win"], base_prob),
                "log_loss": log_loss(test["a_win"], base_prob)})

for name, make in MODELS.items():
    for with_home in (True, False):
        feats = FEATURES if with_home else [f for f in FEATURES if f != "a_is_home"]
        model = make().fit(train[feats], train["a_win"])
        prob = model.predict_proba(test[feats])[:, 1]
        results.append({"model": name,
                        "features": "with home" if with_home else "without home",
                        "accuracy": accuracy_score(test["a_win"], prob > 0.5),
                        "roc_auc": roc_auc_score(test["a_win"], prob),
                        "log_loss": log_loss(test["a_win"], prob)})
        if with_home:
            roc_data[name] = roc_curve(test["a_win"], prob)
            fitted[name] = model

results = pd.DataFrame(results).round(4)
print("\nTest-season results (2024-25):")
print(results.to_string(index=False))




# Permutation importance on the test season: how much worse the random forest's
# ROC-AUC gets when one feature's values are shuffled. Works the same way for every model, unlike the forest's built-in importances.

perm = permutation_importance(fitted["Random forest"], test[FEATURES], test["a_win"],
                              scoring="roc_auc", n_repeats=20, random_state=SEED, n_jobs=-1)
importance = (pd.DataFrame({"feature": FEATURES,
                            "auc_drop_mean": perm.importances_mean,
                            "auc_drop_std": perm.importances_std})
              .sort_values("auc_drop_mean", ascending=False))
print("\nRandom forest permutation importance (drop in test ROC-AUC):")
print(importance.round(4).to_string(index=False))

# Logistic regression coefficients as odds ratios per 1 standard deviation

lr = fitted["Logistic regression"].named_steps["logisticregression"]
odds = pd.DataFrame({"feature": FEATURES, "odds_ratio_per_sd": np.exp(lr.coef_[0])})
print("\nLogistic regression odds ratios (per 1 SD of each feature):")
print(odds.round(3).to_string(index=False))

os.makedirs("figures", exist_ok=True)
results.to_csv("figures/ml_results.csv", index=False)
importance.merge(odds, on="feature").to_csv("figures/ml_feature_importance.csv", index=False)

# chart 6a: ROC curves

COLORS = {"Logistic regression": "#257de0", "Decision tree": "#f47230", "Random forest": "#00b894"}
fig, ax = plt.subplots(figsize=(6, 5.5))
ax.plot([0, 1], [0, 1], color="gray", linestyle="--", linewidth=1)
for name, (fpr, tpr, _) in roc_data.items():
    auc = results.loc[(results["model"] == name) & (results["features"] == "with home"), "roc_auc"].iloc[0]
    ax.plot(fpr, tpr, linewidth=2, color=COLORS[name], label=f"{name} (AUC {auc:.3f})")
# The baseline makes only one kind of guess, so it's a single point
base_pred = test["a_is_home"] == 1
tpr_b = (base_pred & (test["a_win"] == 1)).sum() / (test["a_win"] == 1).sum()
fpr_b = (base_pred & (test["a_win"] == 0)).sum() / (test["a_win"] == 0).sum()
ax.plot(fpr_b, tpr_b, "o", markersize=9, color="#191919", label="Always pick home")
ax.set_xlabel("False positive rate")
ax.set_ylabel("True positive rate")
ax.set_title(f"ROC curves on the {TEST_SEASON} test season")
ax.legend(frameon=False, loc="lower right", fontsize=9)
ax.set_aspect("equal")
style_axes(ax)
plt.tight_layout()
plt.savefig("figures/ml_roc_curves.png", dpi=150)
print("Saved chart to figures/ml_roc_curves.png")

# chart 6b: importance

imp = importance.sort_values("auc_drop_mean")
fig, ax = plt.subplots(figsize=(7, 4.5))
colors = [HOME_COLOR if f == "a_is_home" else "#9aa5b1" for f in imp["feature"]]
ax.barh(imp["feature"], imp["auc_drop_mean"], xerr=imp["auc_drop_std"], height=0.6,
        color=colors, error_kw={"ecolor": "gray", "elinewidth": 1})
ax.axvline(0, color="black", linewidth=1)
ax.set_xlabel("Drop in test ROC-AUC when the feature is shuffled")
ax.set_title("Random forest feature importance (permutation, 2024-25 test season)")
style_axes(ax)
ax.grid(axis="y", visible=False)
ax.grid(axis="x", color="#e7e7e7", linewidth=0.8)
plt.tight_layout()
plt.savefig("figures/ml_feature_importance.png", dpi=150)
print("Saved chart to figures/ml_feature_importance.png")
