"""Run all analysis queries, print the results, save charts and an HTML report.

Usage:  python src/analyze.py
"""
import base64
import html
import re
import sqlite3
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "jobs.db"
OUT = ROOT / "output"

TITLES = {
    "top_skills": "Most requested skills",
    "categories": "Skill categories",
    "language_share": "English vs German postings",
    "reachable": "Which jobs can I reach from Düsseldorf?",
    "top_skill_per_field": "#1 skill per job field",
    "nrw_vs_rest": "Skills near me vs elsewhere",
    "learn_next": "What should I learn next?",
    "match_score": "Weighted match score per posting",
    "funnel": "Application funnel",
}


def load_queries(path=ROOT / "sql/queries.sql") -> dict[str, str]:
    """Split queries.sql into {name: sql} using the '-- name: xyz' markers."""
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.MULTILINE)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def run_all(con) -> dict[str, pd.DataFrame]:
    return {name: pd.read_sql_query(sql, con) for name, sql in load_queries().items()}


def chart_top_skills(df, path):
    df = df.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(df["skill"], df["as_required"], color="#2F6DB5", label="required")
    ax.barh(df["skill"], df["as_nice_to_have"], left=df["as_required"], color="#A9C4E8", label="nice-to-have")
    ax.set_title("Most requested skills in working-student postings", loc="left", fontsize=13, fontweight="bold")
    ax.set_xlabel("number of postings")
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def chart_learn_next(df, path):
    df = df.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh(df["skill"], df["priority"], color="#D9822B")
    ax.set_title("What to learn next (missing skills in reachable jobs)", loc="left", fontsize=13, fontweight="bold")
    ax.set_xlabel("priority  (required = 2 points, nice-to-have = 1 point)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def img_tag(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" alt="{html.escape(path.stem)}">'


def write_report(results: dict[str, pd.DataFrame], con, path: Path):
    n_post = con.execute("SELECT COUNT(*) FROM postings").fetchone()[0]
    n_reach = con.execute("SELECT COUNT(*) FROM v_postings WHERE reachable = 1").fetchone()[0]
    n_eng = con.execute("SELECT COUNT(*) FROM postings WHERE language = 'English'").fetchone()[0]
    n_comp = con.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    tiles = "".join(
        f'<div class="tile"><div class="num">{v}</div><div class="lbl">{k}</div></div>'
        for k, v in [("postings", n_post), ("companies", n_comp),
                     ("reachable from Düsseldorf", n_reach), ("in English", n_eng)]
    )
    sections = []
    for name, df in results.items():
        sections.append(f"<h2>{html.escape(TITLES.get(name, name))}</h2>")
        if name == "top_skills":
            sections.append(img_tag(OUT / "top_skills.png"))
        if name == "learn_next":
            sections.append(img_tag(OUT / "learn_next.png"))
        sections.append(df.to_html(index=False, border=0, classes="t"))
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Job Market Analyzer report</title>
<style>
 body {{ font-family: system-ui, sans-serif; max-width: 960px; margin: 2rem auto; padding: 0 1rem; color: #1d2433; }}
 h1 {{ margin-bottom: .2rem; }} .sub {{ color: #667; margin-top: 0; }}
 h2 {{ margin-top: 2.2rem; border-bottom: 1px solid #e3e6ec; padding-bottom: .3rem; }}
 .tiles {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: .8rem; margin: 1.5rem 0; }}
 .tile {{ background: #f4f6fa; border-radius: 10px; padding: 1rem; }}
 .num {{ font-size: 1.8rem; font-weight: 700; }} .lbl {{ color: #556; font-size: .9rem; }}
 table.t {{ border-collapse: collapse; width: 100%; font-size: .9rem; }}
 table.t th {{ text-align: left; background: #f4f6fa; }}
 table.t th, table.t td {{ padding: .35rem .6rem; border-bottom: 1px solid #eceef2; }}
 img {{ max-width: 100%; }}
</style></head><body>
<h1>Job Market Analyzer</h1>
<p class="sub">Working-student postings in Germany · generated {date.today().isoformat()} from <code>jobs.db</code></p>
<div class="tiles">{tiles}</div>
{''.join(sections)}
</body></html>"""
    path.write_text(page, encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    results = run_all(con)
    for name, df in results.items():
        print(f"\n=== {TITLES.get(name, name)} ===")
        print(df.to_string(index=False))

    chart_top_skills(results["top_skills"], OUT / "top_skills.png")
    chart_learn_next(results["learn_next"], OUT / "learn_next.png")
    write_report(results, con, OUT / "report.html")
    print(f"\nCharts and report saved to {OUT.relative_to(ROOT)}/  (open report.html in a browser)")


if __name__ == "__main__":
    main()
