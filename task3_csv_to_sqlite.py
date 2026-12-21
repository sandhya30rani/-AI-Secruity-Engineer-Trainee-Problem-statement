"""Task 3 - CSV Data Import to a Database.

Step 1  Create the SQLite table (email is UNIQUE, stored lower-case).
Step 2  Stream the CSV with csv.DictReader (works for files of any size).
Step 3  Validate each row: name required, email format, optional integer age.
Step 4  Insert valid rows in batches inside one transaction; skip duplicates.
Step 5  Report inserted / duplicate / rejected rows and show the table.

Usage:  python task3_csv_to_sqlite.py [users.csv] [users.db]
"""
from __future__ import annotations

import csv
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
BATCH = 500

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    age        INTEGER CHECK (age IS NULL OR age BETWEEN 0 AND 130),
    city       TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
"""


def validate(row: dict, line: int) -> tuple[tuple | None, str | None]:
    name = (row.get("name") or "").strip()
    email = (row.get("email") or "").strip().lower()
    age_raw = (row.get("age") or "").strip()
    if not name:
        return None, f"line {line}: name is empty"
    if not EMAIL_RE.match(email):
        return None, f"line {line}: invalid email '{email}'"
    age = None
    if age_raw:
        if not age_raw.isdigit():
            return None, f"line {line}: age '{age_raw}' is not a number"
        age = int(age_raw)
    return (name, email, age, (row.get("city") or "").strip() or None), None


def import_csv(csv_path: Path, db_path: Path) -> dict:
    report = {"read": 0, "inserted": 0, "duplicates": 0, "rejected": []}
    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA)
        batch: list[tuple] = []

        def flush():
            before = conn.total_changes
            conn.executemany(
                "INSERT OR IGNORE INTO users (name, email, age, city) VALUES (?, ?, ?, ?)", batch)
            added = conn.total_changes - before
            report["inserted"] += added
            report["duplicates"] += len(batch) - added
            batch.clear()

        with csv_path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            missing = {"name", "email"} - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"CSV is missing required columns: {missing}")
            with conn:                                   # single transaction
                for line, row in enumerate(reader, start=2):   # line 1 is the header
                    report["read"] += 1
                    record, error = validate(row, line)
                    if error:
                        report["rejected"].append(error)
                        continue
                    batch.append(record)
                    if len(batch) >= BATCH:
                        flush()
                if batch:
                    flush()

        print(f"{'ID':>3}  {'Name':<16} {'Email':<28} {'Age':>3}  City")
        for r in conn.execute("SELECT id, name, email, COALESCE(age,''), COALESCE(city,'') FROM users ORDER BY id"):
            print(f"{r[0]:>3}  {r[1]:<16} {r[2]:<28} {r[3]!s:>3}  {r[4]}")
    return report


def main() -> None:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "users.csv"
    db_path = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "users.db"
    report = import_csv(csv_path, db_path)
    print(f"\nRows read: {report['read']} | inserted: {report['inserted']} | "
          f"duplicates skipped: {report['duplicates']} | rejected: {len(report['rejected'])}")
    for msg in report["rejected"]:
        print("  rejected ->", msg)


if __name__ == "__main__":
    main()
