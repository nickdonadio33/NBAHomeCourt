
import sqlite3
import pandas as pd
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "processed" / "nba_homecourt.db"
CSV_PATH = BASE_DIR / "data" / "raw" / "games.csv"


def load_games():
    """Load NBA game data from CSV into SQLite."""

    if not CSV_PATH.exists():
        print(f"CSV file not found: {CSV_PATH}")
        return

    df = pd.read_csv(CSV_PATH)

    print(f"Loaded {len(df)} games from CSV.")
    print("Columns:", list(df.columns))

    # We will map the CSV columns to the database
    # after checking the actual CSV format.


if __name__ == "__main__":
    load_games()
