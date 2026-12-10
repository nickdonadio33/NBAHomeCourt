"""
Checks on the finished database (data/nba.db). Run after build_features.py:
    python sql/test_database.py

Each check prints PASS or FAIL. The script exits with an error if any check fails.
"""
import sqlite3
import sys

conn = sqlite3.connect("data/nba.db")
failures = 0


def check(description, sql, expected=0):
    """Run a query that returns one number and compare it to the expected value."""
    global failures
    value = conn.execute(sql).fetchone()[0]
    ok = value == expected
    if not ok:
        failures += 1
    print(f"{'PASS' if ok else 'FAIL'}: {description} (got {value}, expected {expected})")


check("30 teams", "SELECT COUNT(*) FROM teams", 30)

check("every team has exactly one arena in every season it played",
      """SELECT COUNT(*) FROM (
             SELECT s.team_id, g.season FROM team_game_stats s JOIN games g USING (game_id)
             GROUP BY s.team_id, g.season) tp
         WHERE (SELECT COUNT(*) FROM team_arenas ta
                WHERE ta.team_id = tp.team_id
                  AND tp.season BETWEEN ta.first_season AND ta.last_season) != 1""")

check("every game has exactly 2 stat rows",
      """SELECT COUNT(*) FROM games g
         WHERE (SELECT COUNT(*) FROM team_game_stats s WHERE s.game_id = g.game_id) != 2""")

check("every game has exactly one winner",
      """SELECT COUNT(*) FROM games g
         WHERE (SELECT SUM(win) FROM team_game_stats s WHERE s.game_id = g.game_id) != 1""")

check("home/away scores in games match points in team_game_stats",
      """SELECT COUNT(*) FROM games g
         JOIN team_game_stats h ON h.game_id = g.game_id AND h.is_home = 1
         JOIN team_game_stats a ON a.game_id = g.game_id AND a.is_home = 0
         WHERE h.points != g.home_score OR a.points != g.away_score""")

check("winner has more points",
      """SELECT COUNT(*) FROM games g
         JOIN team_game_stats s ON s.game_id = g.game_id
         WHERE s.win = 1 AND s.points <= (CASE WHEN s.is_home = 1 THEN g.away_score ELSE g.home_score END)""")

check("no team plays twice on the same day",
      """SELECT COUNT(*) FROM (
             SELECT s.team_id, g.game_date FROM team_game_stats s JOIN games g USING (game_id)
             GROUP BY s.team_id, g.game_date HAVING COUNT(*) > 1)""")

check("all 2019-20 games from 2020-07-30 on are flagged neutral",
      """SELECT COUNT(*) FROM games
         WHERE season = '2019-20' AND game_date >= '2020-07-30' AND neutral_site = 0""")

check("every team-game has a pregame_features row",
      """SELECT COUNT(*) FROM team_game_stats s
         LEFT JOIN pregame_features f ON f.game_id = s.game_id AND f.team_id = s.team_id
         WHERE f.game_id IS NULL""")

check("first game of each season has no rest_days or win % (nothing before it)",
      """SELECT COUNT(*) FROM pregame_features
         WHERE games_played = 0 AND (rest_days IS NOT NULL OR rolling_win_pct IS NOT NULL)""")

check("back_to_back matches rest_days = 0",
      """SELECT COUNT(*) FROM pregame_features
         WHERE (back_to_back = 1) != (rest_days = 0) AND rest_days IS NOT NULL""")

check("home team never travels (non-neutral games, after game 1)",
      """SELECT COUNT(*) FROM pregame_features f
         JOIN team_game_stats s ON s.game_id = f.game_id AND s.team_id = f.team_id
         JOIN games g ON g.game_id = f.game_id
         JOIN games prev ON prev.game_id = (
             SELECT g2.game_id FROM team_game_stats s2 JOIN games g2 ON g2.game_id = s2.game_id
             WHERE s2.team_id = s.team_id AND g2.season = g.season AND g2.game_date < g.game_date
             ORDER BY g2.game_date DESC LIMIT 1)
         WHERE s.is_home = 1 AND g.neutral_site = 0 AND prev.neutral_site = 0
           AND prev.home_team_id = s.team_id
           AND f.travel_distance > 1""")

check("model_data has one row per team-game",
      "SELECT (SELECT COUNT(*) FROM model_data) - (SELECT COUNT(*) FROM team_game_stats)")

conn.close()
if failures:
    sys.exit(f"\n{failures} check(s) failed")
print("\nAll checks passed!")
