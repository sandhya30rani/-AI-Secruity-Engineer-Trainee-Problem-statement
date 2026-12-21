"""Task 1 - API Data Retrieval and Storage.

Step 1  Fetch a list of books (title, author, publication year) from a public REST API.
Step 2  Normalise the JSON into clean Python records.
Step 3  Create a SQLite table and upsert the records (re-running never duplicates rows).
Step 4  Read the rows back from SQLite and display them as a table.

API used: Open Library Search API (free, no key) - https://openlibrary.org/search.json
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import requests

API_URL = "https://openlibrary.org/search.json"
DB_PATH = Path(__file__).with_name("library.db")


# ---------- Step 1: fetch ----------
def fetch_books(query: str = "python programming", limit: int = 15) -> list[dict]:
    params = {"q": query, "limit": limit, "fields": "key,title,author_name,first_publish_year"}
    resp = requests.get(API_URL, params=params, timeout=15,
                        headers={"User-Agent": "books-assignment/1.0"})
    resp.raise_for_status()                      # surface HTTP errors (4xx/5xx)
    return resp.json().get("docs", [])


# ---------- Step 2: normalise ----------
def normalise(docs: list[dict]) -> list[tuple]:
    rows = []
    for d in docs:
        title = (d.get("title") or "").strip()
        if not title:
            continue                             # skip records without a title
        authors = ", ".join(d.get("author_name") or ["Unknown"])
        year = d.get("first_publish_year")       # may be missing -> NULL
        rows.append((d.get("key"), title, authors, year))
    return rows


# ---------- Step 3: store ----------
SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    source_key       TEXT UNIQUE NOT NULL,       -- Open Library work id, natural key
    title            TEXT NOT NULL,
    author           TEXT NOT NULL,
    publication_year INTEGER CHECK (publication_year IS NULL OR publication_year BETWEEN 0 AND 2100),
    fetched_at       TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_books_year ON books(publication_year);
"""


def store(conn: sqlite3.Connection, rows: list[tuple]) -> int:
    conn.executescript(SCHEMA)
    with conn:                                   # one transaction: all rows or none
        cur = conn.executemany(
            """INSERT INTO books (source_key, title, author, publication_year)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(source_key) DO UPDATE SET
                   title = excluded.title,
                   author = excluded.author,
                   publication_year = excluded.publication_year,
                   fetched_at = datetime('now')""",
            rows,
        )
    return cur.rowcount


# ---------- Step 4: display ----------
def display(conn: sqlite3.Connection) -> None:
    rows = conn.execute(
        "SELECT title, author, COALESCE(publication_year, '-') FROM books "
        "ORDER BY publication_year IS NULL, publication_year DESC, title"
    ).fetchall()
    print(f"{'Title':<48} {'Author':<30} {'Year':>4}")
    print("-" * 84)
    for title, author, year in rows:
        print(f"{title[:47]:<48} {author[:29]:<30} {year!s:>4}")
    print(f"\n{len(rows)} books stored in {DB_PATH.name}")


def main() -> None:
    query = sys.argv[1] if len(sys.argv) > 1 else "python programming"
    try:
        docs = fetch_books(query)
    except requests.RequestException as exc:
        sys.exit(f"API request failed: {exc}")
    rows = normalise(docs)
    with sqlite3.connect(DB_PATH) as conn:
        store(conn, rows)
        display(conn)


if __name__ == "__main__":
    main()
