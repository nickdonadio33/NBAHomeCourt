"""
Step 3

For every team in every game, using ONLY that team's earlier games in the
same season (regular season and playoffs together, in date order):
    games_played        how many games the team had already played this season
    rest_days           days off since its last game (0 = back-to-back); NULL for game 1
    back_to_back        1 if it also played the day before
    travel_distance     miles from where it played last to where this game is played (the first game of a season is measured from its home arena)
    rolling_win_pct     win % in its earlier games this season; NULL for game 1
    avg_points_scored   average points scored in its earlier games this season
    avg_points_allowed  average points allowed in its earlier games this season

Where a game is played:
    neutral game listed in data/neutral_games.csv -> that city's coordinates
    2019-20 bubble game                           -> Orlando bubble (ESPN Wide World of Sports)
    other neutral game                            -> unknown, so travel to/from it is NULL
    normal game                                   -> home team's arena that season (team_arenas)

Run after build_database.py:
    python src/build_features.py
"""
import sqlite3
import numpy as np
import pandas as pd

DB_FILE = "data/nba.db"
BUBBLE_LAT, BUBBLE_LON = 28.337, -81.556

conn = sqlite3.connect(DB_FILE)
conn.execute("PRAGMA foreign_keys = ON")

# One row per team per game, with the opponent's score and the home team
team_games = pd.read_sql("""
    SELECT s.game_id, s.team_id, s.win, s.points,
           CASE WHEN s.is_home = 1 THEN g.away_score ELSE g.home_score END AS points_allowed,
           g.game_date, g.season, g.home_team_id, g.neutral_site, g.neutral_reason,
           ht.abbreviation AS home_abbrev, at.abbreviation AS away_abbrev
    FROM team_game_stats s
    JOIN games g  ON g.game_id = s.game_id
    JOIN teams ht ON ht.team_id = g.home_team_id
    JOIN teams at ON at.team_id = g.away_team_id
""", conn)
team_games["game_date"] = pd.to_datetime(team_games["game_date"])

# game locations

team_arenas = pd.read_sql("""
    SELECT ta.team_id, ta.first_season, ta.last_season, a.latitude, a.longitude
    FROM team_arenas ta JOIN arenas a ON a.arena_id = ta.arena_id
""", conn)


def arena_location(team_id, season):
    """Coordinates of a team's home arena in a given season."""
    match = team_arenas[(team_arenas["team_id"] == team_id) &
                        (team_arenas["first_season"] <= season) &
                        (team_arenas["last_season"] >= season)]
    if len(match) != 1:
        raise ValueError(f"No single arena for team {team_id} in {season}")
    return match.iloc[0]["latitude"], match.iloc[0]["longitude"]


neutral_csv = pd.read_csv("data/neutral_games.csv")
neutral_coords = {}
for r in neutral_csv.itertuples():
    neutral_coords[(r.game_date, tuple(sorted([r.team1, r.team2])))] = (r.latitude, r.longitude)


def game_location(row):
    if row.neutral_site == 0:
        return arena_location(row.home_team_id, row.season)
    key = (row.game_date.strftime("%Y-%m-%d"), tuple(sorted([row.home_abbrev, row.away_abbrev])))
    if key in neutral_coords:
        return neutral_coords[key]
    if row.neutral_reason == "bubble":
        return BUBBLE_LAT, BUBBLE_LON
    return np.nan, np.nan


locations = team_games.drop_duplicates("game_id").apply(game_location, axis=1, result_type="expand")
locations.columns = ["lat", "lon"]
locations["game_id"] = team_games.drop_duplicates("game_id")["game_id"].values
team_games = team_games.merge(locations, on="game_id")


def miles_between(lat1, lon1, lat2, lon2):
    """Great-circle (haversine) distance in miles. Works on whole columns at once."""
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    a = (np.sin((lat2 - lat1) / 2) ** 2 +
         np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 3958.8 * 2 * np.arcsin(np.sqrt(a))


# features

team_games = team_games.sort_values(["team_id", "season", "game_date"]).reset_index(drop=True)
by_team_season = team_games.groupby(["team_id", "season"])

# Earlier games only: shift(1) moves each value down one row inside the group,
# so a game never sees its own result.
team_games["games_played"] = by_team_season.cumcount()
prev_date = by_team_season["game_date"].shift(1)
days_between = (team_games["game_date"] - prev_date).dt.days
team_games["rest_days"] = days_between - 1
team_games["back_to_back"] = (days_between == 1).astype(int)

team_games["rolling_win_pct"] = (by_team_season["win"].transform(lambda s: s.shift(1).expanding().mean()))
team_games["avg_points_scored"] = (by_team_season["points"].transform(lambda s: s.shift(1).expanding().mean()))
team_games["avg_points_allowed"] = (by_team_season["points_allowed"].transform(lambda s: s.shift(1).expanding().mean()))

# Travel: from the previous game's location, or from the home arena for game 1
prev_lat = by_team_season["lat"].shift(1)
prev_lon = by_team_season["lon"].shift(1)
first_game = team_games["games_played"] == 0
home_coords = team_games[first_game].apply(lambda r: arena_location(r.team_id, r.season), axis=1)
prev_lat[first_game] = [c[0] for c in home_coords]
prev_lon[first_game] = [c[1] for c in home_coords]
team_games["travel_distance"] = miles_between(prev_lat, prev_lon, team_games["lat"], team_games["lon"]).round(1)

for col in ["rolling_win_pct", "avg_points_scored", "avg_points_allowed"]:
    team_games[col] = team_games[col].round(4)

# save
conn.execute("DELETE FROM pregame_features")


def clean(value):
    return None if pd.isna(value) else value


cols = ["game_id", "team_id", "games_played", "rest_days", "back_to_back", "travel_distance",
        "rolling_win_pct", "avg_points_scored", "avg_points_allowed"]
records = [tuple(clean(v) for v in row) for row in team_games[cols].itertuples(index=False)]
records = [(r[0], int(r[1]), int(r[2]), r[3], int(r[4])) + r[5:] for r in records]
conn.executemany(f"""
    INSERT INTO pregame_features ({", ".join(cols)})
    VALUES ({", ".join("?" * len(cols))})""", records)
conn.commit()

print(f"Saved pregame features for {len(records)} team-games")
print(pd.read_sql("""
    SELECT COUNT(*) AS rows,
           ROUND(AVG(rest_days), 2)       AS avg_rest_days,
           ROUND(AVG(back_to_back), 3)    AS back_to_back_share,
           ROUND(AVG(travel_distance), 1) AS avg_travel_miles,
           SUM(travel_distance IS NULL)   AS travel_missing
    FROM pregame_features""", conn).to_string(index=False))
conn.close()
