"""Build the SQLite database from the CSV files.

Usage:  python src/load.py
"""
import csv
import sqlite3
from pathlib import Path

from skills import category_of

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "jobs.db"


def get_or_create(cur, table, name, **extra):
    """Return the id of a row with this name, inserting it first if needed."""
    row = cur.execute(f"SELECT id FROM {table} WHERE name = ?", (name,)).fetchone()
    if row:
        return row[0]
    cols = ["name", *extra]
    cur.execute(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        (name, *extra.values()),
    )
    return cur.lastrowid


def split_skills(value: str | None) -> list[str]:
    """'Python; SQL;;Azure' -> ['Python', 'SQL', 'Azure']"""
    return [s.strip() for s in (value or "").split(";") if s.strip()]


def insert_posting(cur, p: dict) -> int:
    """Insert one posting (a dict like a CSV row) with its company and skills."""
    company_id = get_or_create(cur, "companies", p["company"], industry=p.get("industry") or None)
    cur.execute(
        """INSERT INTO postings (company_id, title, city, region, work_mode, language, field,
                                 min_experience_years, date_seen, status, source_url)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            company_id, p["title"], p.get("city") or None, p.get("region") or None,
            p.get("work_mode") or None, p["language"], p.get("field") or None,
            int(p.get("min_experience_years") or 0), p.get("date_seen") or None,
            p.get("status") or "new", p.get("source_url") or None,
        ),
    )
    posting_id = cur.lastrowid
    for column, required in (("required_skills", 1), ("nice_to_have", 0)):
        for skill in split_skills(p.get(column)):
            skill_id = get_or_create(cur, "skills", skill, category=category_of(skill))
            # if a skill is listed twice, keep it as required
            cur.execute(
                """INSERT INTO posting_skills (posting_id, skill_id, required) VALUES (?, ?, ?)
                   ON CONFLICT (posting_id, skill_id) DO UPDATE SET required = MAX(required, excluded.required)""",
                (posting_id, skill_id, required),
            )
    return posting_id


def build_database(db_path=DB_PATH, postings_csv=ROOT / "data/postings.csv",
                   my_skills_csv=ROOT / "data/my_skills.csv") -> sqlite3.Connection:
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
    cur = con.cursor()

    with open(postings_csv, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            insert_posting(cur, row)

    with open(my_skills_csv, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            skill_id = get_or_create(cur, "skills", row["skill"], category=category_of(row["skill"]))
            cur.execute("INSERT OR IGNORE INTO my_skills VALUES (?)", (skill_id,))

    con.commit()
    return con


if __name__ == "__main__":
    con = build_database()
    n = con.execute("SELECT COUNT(*) FROM postings").fetchone()[0]
    s = con.execute("SELECT COUNT(*) FROM skills").fetchone()[0]
    c = con.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    print(f"Database built: {n} postings, {c} companies, {s} skills -> {DB_PATH.name}")
