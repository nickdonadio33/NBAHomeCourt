
import sqlite3

# Create a temporary database
conn = sqlite3.connect(":memory:")
conn.execute("PRAGMA foreign_keys = ON")

# Load the project schema
with open("sql/schema.sql", "r") as file:
    conn.executescript(file.read())

print("Schema loaded successfully!")

# Add sample teams
conn.execute(
    "INSERT INTO teams VALUES (1, 'Boston Celtics', 'BOS', NULL)"
)
conn.execute(
    "INSERT INTO teams VALUES (2, 'New York Knicks', 'NYK', NULL)"
)

# Add a sample game
conn.execute("""
    INSERT INTO games (
        game_id, game_date, season, season_type,
        home_team_id, away_team_id
    )
    VALUES ('TEST1', '2024-01-01', '2023-24',
            'Regular Season', 1, 2)
""")

print("Valid game accepted!")

# Test valid basketball statistics
conn.execute("""
    INSERT INTO team_game_stats (
        game_id, team_id, is_home,
        field_goals_made, field_goals_attempted
    )
    VALUES ('TEST1', 1, 1, 10, 20)
""")

print("Valid statistics accepted!")

# Test impossible shooting statistics
try:
    conn.execute("""
        INSERT INTO team_game_stats (
            game_id, team_id, is_home,
            field_goals_made, field_goals_attempted
        )
        VALUES ('TEST1', 2, 0, 25, 20)
    """)
    print("ERROR: Impossible statistics accepted!")
except sqlite3.IntegrityError:
    print("SUCCESS: Impossible statistics rejected!")

# Test negative scores
try:
    conn.execute("""
        INSERT INTO games (
            game_id, game_date, season, season_type,
            home_team_id, away_team_id, home_score
        )
        VALUES ('TEST2', '2024-01-02', '2023-24',
                'Regular Season', 1, 2, -10)
    """)
    print("ERROR: Negative score accepted!")
except sqlite3.IntegrityError:
    print("SUCCESS: Negative score rejected!")

# Test that an invalid update is rejected
try:
    conn.execute("""
        UPDATE team_game_stats
        SET is_home = 0
        WHERE game_id = 'TEST1' AND team_id = 1
    """)
    print("ERROR: Invalid update accepted!")
except sqlite3.IntegrityError:
    print("SUCCESS: Invalid update rejected!")
conn.close()
print("All tests completed!")
