"""
Step 4: run every query in sql/queries.sql against data/nba.db.

Prints each result and saves it to results/sql/<query name>.csv.

Run after build_features.py:
    python src/run_queries.py
"""
import os
import re
import sqlite3
import pandas as pd

DB_FILE = "data/nba.db"
OUT_DIR = "results/sql"

with open("sql/queries.sql") as f:
    text = f.read()

# Split the file at each "-- name: something" line

pieces = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.MULTILINE)
queries = dict(zip(pieces[1::2], pieces[2::2]))

os.makedirs(OUT_DIR, exist_ok=True)
conn = sqlite3.connect(DB_FILE)
for name, sql in queries.items():
    result = pd.read_sql(sql, conn)
    result.to_csv(f"{OUT_DIR}/{name}.csv", index=False)
    print(f"\n=== {name} ({len(result)} rows)")
    print(result.head(15).to_string(index=False))
conn.close()
print(f"\nSaved {len(queries)} results to {OUT_DIR}/")
