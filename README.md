# Beyond the Home Court: Measuring Home-Court Advantage in the NBA

CS 210 – Data Management in Data Science, Fall 2026
Cleopatra Curis and Nick Donadio

How much does playing at home increase an NBA team's chance of winning,
and what drives that advantage once team strength, rest, and travel are
accounted for?

## Folders
- `data/raw` – untouched data pulled from nba_api and Basketball-Reference (not committed)
- `data/processed` – cleaned data (not committed; rebuilt by scripts)
- `sql` – SQLite schema and queries
- `src` – Python scripts (data pull, cleaning, features, analysis)
- `notebooks` – exploration and charts (one notebook per person to avoid merge conflicts)
- `meeting_notes` – weekly notes and task assignments
- `results/sql` – output of the SQL queries

## How to rebuild everything
Run these from the top folder of the repo, in order:

```
pip install -r requirements.txt
python src/download_games.py     # 1. download game logs from NBA.com into data/raw/
python src/build_database.py     # 2. build data/nba.db (teams, arenas, games, box scores)
python src/build_features.py     # 3. add pregame features (rest, back-to-backs, travel, form)
python sql/test_database.py      # 4. check the database
python src/run_queries.py        # 5. run sql/queries.sql, save results to results/sql/
```

Then the analysis (each script reads `data/nba.db` and saves its tables and
charts to `figures/`):

```
python src/home_win_by_season.py       # chart 1: home win % by season, z-tests
python src/home_advantage_by_team.py   # chart 2: home advantage by team, bootstrap CIs
python src/box_score_comparison.py     # chart 3: home vs away box scores, paired t-tests
python src/regular_vs_playoffs.py      # chart 4: regular season vs playoffs
python src/rest_and_travel.py          # chart 5: win % by rest and travel
python src/logistic_regression.py      # home advantage after controlling for strength, rest, travel
python src/ml_models.py                # chart 6: ML models, ROC curves, feature importance
```

Neutral-site games (2020 Orlando bubble, international games, NBA Cup games in
Las Vegas) are flagged with `games.neutral_site = 1` and left out of the
home/away numbers. The known ones are listed in `data/neutral_games.csv`.