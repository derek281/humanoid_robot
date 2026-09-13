#!/usr/bin/env python3
from pathlib import Path
import sqlite3
import sys

bag = Path(__file__).resolve().parent
dbs = sorted(bag.glob("*.db3"))
if len(dbs) != 1:
    raise SystemExit(f"Expected exactly one .db3 file, found {len(dbs)}")

conn = sqlite3.connect(str(dbs[0]))
cur = conn.cursor()
print("integrity:", cur.execute("PRAGMA integrity_check").fetchone()[0])
print("topics:")
for row in cur.execute(
    "SELECT id, name, type, serialization_format FROM topics ORDER BY id"
):
    print(" ", row)
print("messages:", cur.execute("SELECT COUNT(*) FROM messages").fetchone()[0])
print("timestamp range:", cur.execute(
    "SELECT MIN(timestamp), MAX(timestamp) FROM messages"
).fetchone())
conn.close()
