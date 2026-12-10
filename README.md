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
pip install nba_api pandas numpy
python src/download_games.py     # 1. download game logs from NBA.com into data/raw/
python src/build_database.py     # 2. build data/nba.db (teams, arenas, games, box scores)
python src/build_features.py     # 3. add pregame features (rest, back-to-backs, travel, form)
python sql/test_database.py      # 4. check the database
python src/run_queries.py        # 5. run sql/queries.sql, save results to results/sql/
```

Neutral-site games (2020 Orlando bubble, international games, NBA Cup games in
Las Vegas) are flagged with `games.neutral_site = 1` and left out of the
home/away numbers. The known ones are listed in `data/neutral_games.csv`.