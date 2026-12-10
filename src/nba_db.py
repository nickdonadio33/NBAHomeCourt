"""
Shared helpers for the analysis scripts: read from data/nba.db and keep the
chart colors the same in every figure.

"""
import os
import sys
import sqlite3
import pandas as pd

DB_FILE = "data/nba.db"

# Chart colors (same in every figure)
HOME_COLOR = "#257de0"      # blue
AWAY_COLOR = "#f47230"      # orange
TEXT_COLOR = "#666666"      # axis labels, notes
GRID_COLOR = "#e7e7e7"


def query(sql, params=()):
    """Run a SQL query on data/nba.db and return the result as a DataFrame."""
    if not os.path.exists(DB_FILE):
        sys.exit("data/nba.db not found. Build it first (see README: "
                 "download_games.py, build_database.py, build_features.py).")
    conn = sqlite3.connect(DB_FILE)
    result = pd.read_sql(sql, conn, params=params)
    conn.close()
    return result


def game_level_data(season_type="Regular Season", min_games=10):
    """
    One row per game (not per team), seen from the HOME team's side, with
    both teams' pregame features. Neutral-site games are left out because
    they have no real home team.

    min_games: skip games where either team has played fewer than this many
    games so far that season, because early-season averages are too noisy.
    """
    games = query("""
        SELECT h.game_id, h.game_date, h.season, h.season_type,
               h.win                    AS home_win,
               h.rolling_win_pct        AS home_win_pct,
               h.avg_points_scored - h.avg_points_allowed AS home_net_points,
               h.rest_days              AS home_rest_days,
               h.back_to_back           AS home_back_to_back,
               h.travel_distance        AS home_travel,
               h.opp_rolling_win_pct    AS away_win_pct,
               h.opp_avg_points_scored - h.opp_avg_points_allowed AS away_net_points,
               h.opp_rest_days          AS away_rest_days,
               h.opp_back_to_back       AS away_back_to_back,
               h.opp_travel_distance    AS away_travel
        FROM model_data h
        WHERE h.is_home = 1
          AND h.neutral_site = 0
          AND h.season_type = ?
          AND h.games_played >= ?
          AND h.opp_games_played >= ?
    """, params=(season_type, min_games, min_games))
    return games.dropna().reset_index(drop=True)


def style_axes(ax):
    """Light gridlines, no top/right border, gray tick labels."""
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#c2c2c2")
    ax.tick_params(colors=TEXT_COLOR)
