"""Add a new job posting: paste the description into a text file,
required and nice-to-have skills are detected automatically.

Usage:
    python src/add_posting.py --company "Example GmbH" --title "Working Student Data" \
        --city Köln --region NRW --work-mode hybrid --language English \
        --field "Data & Analytics" --url https://... --text posting.txt

The posting is appended to data/postings.csv (so it survives a rebuild)
and inserted into jobs.db right away.
"""
import argparse
import csv
import sqlite3
import sys
from datetime import date
from pathlib import Path

from load import DB_PATH, ROOT, insert_posting
from skills import extract_skills_detailed

FIELDS = ["company", "industry", "title", "city", "region", "work_mode", "language", "field",
          "min_experience_years", "date_seen", "status", "required_skills", "nice_to_have", "source_url"]


def find_duplicate(con, company: str, title: str, url: str):
    """Return the id of an existing posting with the same company + title (or the same URL)."""
    row = con.execute(
        """SELECT id FROM v_postings
           WHERE (lower(company) = lower(?) AND lower(title) = lower(?))
              OR (? <> '' AND source_url = ?)""",
        (company, title, url, url),
    ).fetchone()
    return row[0] if row else None


def open_database() -> sqlite3.Connection:
    """Open jobs.db, or stop with a clear message if it has not been built yet."""
    if not DB_PATH.exists():
        sys.exit(f"{DB_PATH.name} not found - run `python src/load.py` first.")
    con = sqlite3.connect(DB_PATH)
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'postings'").fetchone():
        sys.exit(f"{DB_PATH.name} has no tables - run `python src/load.py` first.")
    con.execute("PRAGMA foreign_keys = ON")
    return con


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--company", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--text", required=True, help="text file with the job description")
    ap.add_argument("--industry", default="")
    ap.add_argument("--city", default="")
    ap.add_argument("--region", default="")
    ap.add_argument("--work-mode", choices=["on-site", "hybrid", "remote"])
    ap.add_argument("--language", choices=["German", "English"], default="German")
    ap.add_argument("--field", default="")
    ap.add_argument("--min-experience-years", type=int, default=0)
    ap.add_argument("--status", choices=["new", "applied", "skipped", "maybe"], default="new")
    ap.add_argument("--url", default="")
    ap.add_argument("--dry-run", action="store_true", help="only show the detected skills")
    args = ap.parse_args()

    con = open_database()
    dup = find_duplicate(con, args.company, args.title, args.url)
    if dup:
        sys.exit(f"Already in the database (posting id {dup}): '{args.title}' at {args.company}. Nothing added.")

    skills = extract_skills_detailed(Path(args.text).read_text(encoding="utf-8"))
    print("Required:    ", ", ".join(skills["required"]) or "-")
    print("Nice-to-have:", ", ".join(skills["nice_to_have"]) or "-")
    if args.dry_run:
        return

    row = {
        "company": args.company, "industry": args.industry, "title": args.title,
        "city": args.city, "region": args.region, "work_mode": args.work_mode or "",
        "language": args.language, "field": args.field,
        "min_experience_years": args.min_experience_years,
        "date_seen": date.today().isoformat(), "status": args.status,
        "required_skills": ";".join(skills["required"]),
        "nice_to_have": ";".join(skills["nice_to_have"]),
        "source_url": args.url,
    }
    # Insert into the database first (not committed yet): if the row is invalid
    # (e.g. a CHECK constraint fails) nothing is written to the CSV either.
    try:
        insert_posting(con.cursor(), row)
        with open(ROOT / "data/postings.csv", "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=FIELDS).writerow(row)
    except Exception:
        con.rollback()
        raise
    con.commit()
    print(f"Added '{args.title}' at {args.company}.")


if __name__ == "__main__":
    main()
