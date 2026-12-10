"""
Step 2

The database is rebuilt from scratch every time, so it is safe to run again.

Run from the repo's top folder:
    python src/build_database.py
"""
import os
import sys
import sqlite3
import pandas as pd

DB_FILE = "data/nba.db"
RAW_FILES = {
    "Regular Season": "data/raw/team_games_regular.csv",
    "Playoffs":       "data/raw/team_games_playoffs.csv",
}
BUBBLE_START = "2020-07-30"   # 2019-20 games from this date on were in the Orlando bubble

# load raw data

parts = []
for season_type, path in RAW_FILES.items():
    if not os.path.exists(path):
        sys.exit(f"Missing {path}. Run src/download_games.py first.")
    df = pd.read_csv(path, dtype={"GAME_ID": str})
    df["SEASON_TYPE"] = season_type
    parts.append(df)

rows = pd.concat(parts, ignore_index=True)
rows["GAME_ID"] = rows["GAME_ID"].str.zfill(10)
rows["GAME_DATE"] = pd.to_datetime(rows["GAME_DATE"]).dt.strftime("%Y-%m-%d")
rows = rows.drop_duplicates(subset=["GAME_ID", "TEAM_ID"])
print(f"Loaded {len(rows)} team-game rows")

# Every game should have exactly two rows (one per team)

counts = rows.groupby("GAME_ID").size()
bad = counts[counts != 2]
if len(bad) > 0:
    print(f"WARNING: dropping {len(bad)} games that don't have exactly 2 rows:",
          list(bad.index[:10]))
    rows = rows[~rows["GAME_ID"].isin(bad.index)]

rows["IS_VS"] = rows["MATCHUP"].str.contains("vs.", regex=False)

# start a fresh database

os.makedirs("data", exist_ok=True)
if os.path.exists(DB_FILE):
    os.remove(DB_FILE)
conn = sqlite3.connect(DB_FILE)
conn.execute("PRAGMA foreign_keys = ON")
with open("sql/schema.sql") as f:
    conn.executescript(f.read())

# teams
# Use each team's most recent name and abbreviation

latest = rows.sort_values("GAME_DATE").groupby("TEAM_ID").tail(1)
teams = latest[["TEAM_ID", "TEAM_NAME", "TEAM_ABBREVIATION"]].copy()
abbrev_to_id = dict(zip(teams["TEAM_ABBREVIATION"], teams["TEAM_ID"]))
print(f"Teams found: {len(teams)}")

#arenas + team_arenas

arena_csv = pd.read_csv("data/arenas.csv")
unknown = set(arena_csv["team_abbrev"]) - set(abbrev_to_id)
if unknown:
    sys.exit(f"arenas.csv has abbreviations not in the game data: {unknown}")
missing = set(abbrev_to_id) - set(arena_csv["team_abbrev"])
if missing:
    sys.exit(f"These teams have no row in arenas.csv: {missing}")

# One arena row per building (LAL and LAC shared Crypto.com Arena)

arenas = (arena_csv[["arena_name", "city", "latitude", "longitude"]]
          .drop_duplicates(subset=["arena_name", "city"])
          .reset_index(drop=True))
arenas["arena_id"] = arenas.index + 1
conn.executemany(
    "INSERT INTO arenas (arena_id, arena_name, city, latitude, longitude) VALUES (?, ?, ?, ?, ?)",
    arenas[["arena_id", "arena_name", "city", "latitude", "longitude"]].values.tolist())

team_arenas = arena_csv.merge(arenas[["arena_id", "arena_name", "city"]], on=["arena_name", "city"])
team_arenas["team_id"] = team_arenas["team_abbrev"].map(abbrev_to_id)

# Current arena = the row with the latest last_season

current = team_arenas.sort_values("last_season").groupby("team_id").tail(1)
teams["arena_id"] = teams["TEAM_ID"].map(dict(zip(current["team_id"], current["arena_id"])))

conn.executemany(
    "INSERT INTO teams (team_id, team_name, abbreviation, arena_id) VALUES (?, ?, ?, ?)",
    [(int(r.TEAM_ID), r.TEAM_NAME, r.TEAM_ABBREVIATION, int(r.arena_id))
     for r in teams.itertuples()])
conn.executemany(
    "INSERT INTO team_arenas (team_id, arena_id, first_season, last_season) VALUES (?, ?, ?, ?)",
    [(int(r.team_id), int(r.arena_id), r.first_season, r.last_season)
     for r in team_arenas.itertuples()])

# games

neutral_csv = pd.read_csv("data/neutral_games.csv")
# Key each known neutral game by date + the two teams (in alphabetical order)
neutral_lookup = {}
for r in neutral_csv.itertuples():
    key = (r.game_date, tuple(sorted([r.team1, r.team2])))
    neutral_lookup[key] = r.reason
matched_neutral = set()

games = []
stats = []
for game_id, g in rows.groupby("GAME_ID"):
    g = g.sort_values("TEAM_ABBREVIATION")
    home_rows = g[g["IS_VS"]]
    first = g.iloc[0]
    date, season, season_type = first["GAME_DATE"], first["SEASON"], first["SEASON_TYPE"]

    neutral_reason = None
    if len(home_rows) == 1:
        home = home_rows.iloc[0]
        away = g[~g["IS_VS"]].iloc[0]
    elif len(home_rows) == 0:
        # nba_api lists both teams as "@" (no home team). Pick one so the
        # row fits the table; the game is flagged neutral and left out of
        # the home/away analysis anyway.
        home, away = g.iloc[0], g.iloc[1]
        neutral_reason = "no_home_team"
    else:
        print(f"WARNING: {game_id} has two home rows, skipping")
        continue

    key = (date, tuple(sorted([home["TEAM_ABBREVIATION"], away["TEAM_ABBREVIATION"]])))
    if key in neutral_lookup:
        neutral_reason = neutral_lookup[key]
        matched_neutral.add(key)
    elif season == "2019-20" and date >= BUBBLE_START:
        neutral_reason = "bubble"

    games.append((game_id, date, season, season_type,
                  int(home["TEAM_ID"]), int(away["TEAM_ID"]),
                  int(home["PTS"]), int(away["PTS"]),
                  None,                                   # attendance (not collected)
                  1 if neutral_reason else 0, neutral_reason))

    for team_row, is_home in [(home, 1), (away, 0)]:
        stats.append((game_id, int(team_row["TEAM_ID"]), is_home,
                      1 if team_row["WL"] == "W" else 0,
                      team_row["PTS"], team_row["FGM"], team_row["FGA"],
                      team_row["FG3M"], team_row["FG3A"],
                      team_row["FTM"], team_row["FTA"],
                      team_row["OREB"], team_row["DREB"], team_row["REB"],
                      team_row["AST"], team_row["STL"], team_row["BLK"],
                      team_row["TOV"], team_row["PF"]))

conn.executemany("""
    INSERT INTO games (game_id, game_date, season, season_type,
                       home_team_id, away_team_id, home_score, away_score,
                       attendance, neutral_site, neutral_reason)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", games)


def clean(value):
    """Turn pandas missing values into None (SQL NULL) and numbers into plain ints."""
    return None if pd.isna(value) else int(value)


conn.executemany("""
    INSERT INTO team_game_stats (game_id, team_id, is_home, win, points,
        field_goals_made, field_goals_attempted,
        three_pointers_made, three_pointers_attempted,
        free_throws_made, free_throws_attempted,
        offensive_rebounds, defensive_rebounds, rebounds,
        assists, steals, blocks, turnovers, personal_fouls)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
    [s[:4] + tuple(clean(v) for v in s[4:]) for s in stats])

conn.commit()

# summary

print("\nGames loaded:")
print(pd.read_sql("""
    SELECT season, season_type, COUNT(*) AS games, SUM(neutral_site) AS neutral
    FROM games GROUP BY season, season_type ORDER BY season, season_type""", conn)
    .to_string(index=False))

print("\nNeutral-site games by reason:")
print(pd.read_sql("""
    SELECT neutral_reason, COUNT(*) AS games FROM games
    WHERE neutral_site = 1 GROUP BY neutral_reason""", conn).to_string(index=False))

unmatched = set(neutral_lookup) - matched_neutral
if unmatched:
    print("\nRows in data/neutral_games.csv that matched no game "
          "(check the date/teams, or the game isn't in the data):")
    for date, pair in sorted(unmatched):
        print("   ", date, pair[0], "vs", pair[1])

conn.close()
print(f"\nSaved database to {DB_FILE}")
