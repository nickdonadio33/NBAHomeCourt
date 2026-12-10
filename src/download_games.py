"""
Step 1: download team game logs from NBA.com with nba_api.

Saves two files (one row per team per game):
    data/raw/team_games_regular.csv   (same file Nick's analysis scripts use)
    data/raw/team_games_playoffs.csv

A file that already exists is skipped. Delete it to download it again.

Run from the repo's top folder:
    python src/download_games.py
"""
import os
import time
import pandas as pd
from nba_api.stats.endpoints import leaguegamefinder

SEASONS = ["2018-19", "2019-20", "2020-21", "2021-22",
           "2022-23", "2023-24", "2024-25"]

FILES = {
    "Regular Season": "data/raw/team_games_regular.csv",
    "Playoffs":       "data/raw/team_games_playoffs.csv",
}

os.makedirs("data/raw", exist_ok=True)

for season_type, path in FILES.items():
    if os.path.exists(path):
        print(f"{path} already exists, skipping")
        continue

    parts = []
    for season in SEASONS:
        print(f"Downloading {season} {season_type} ...")
        df = leaguegamefinder.LeagueGameFinder(
            season_nullable=season,
            season_type_nullable=season_type,
            league_id_nullable="00",          # "00" = NBA
        ).get_data_frames()[0]
        df["SEASON"] = season
        parts.append(df)
        time.sleep(1)   # pause so NBA.com doesn't block us for asking too fast

    games = pd.concat(parts, ignore_index=True)

    # GAME_ID has leading zeros ("0022300001"), so make sure it stays text

    games["GAME_ID"] = games["GAME_ID"].astype(str).str.zfill(10)
    games.to_csv(path, index=False)
    print(f"Saved {len(games)} rows to {path}")
