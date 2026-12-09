# Job Market Analyzer

A SQL project built during my own search for a working-student position in Germany.
I store job postings in a **SQLite** database and use SQL to answer real questions:
which skills are requested most, which jobs I can reach from Düsseldorf, what I should learn next,
and how well my skills match each posting.

**Tech:** Python · SQLite · SQL (JOINs, CTEs, window functions, views) · pandas · matplotlib · pytest

![Top skills](output/top_skills.png)

## Data

33 real working-student postings (IT, data, software, AI) collected in December 2026:
postings I read during my own applications plus postings from public job boards
(StepStone, Studyflix, JOIN, Personio, company career pages). Each posting stores its
**required** and **nice-to-have** skills separately, and every job-board posting keeps its `source_url`
so the data can be checked. New postings can be added at any time (see below).

## Database design

```
companies (id, name, industry)
    │ 1
    │ n
postings (id, company_id, title, city, region, work_mode, language, field, status, source_url, ...)
    │ n
    │ m      via posting_skills (posting_id, skill_id, required)
skills (id, name, category) ──── my_skills (skill_id)

view v_postings = postings + company name + "reachable from Düsseldorf" flag
```

- `posting_skills.required` = 1 for required skills, 0 for nice-to-have ("ideally", "a plus", "von Vorteil").
- `CHECK` constraints keep values clean (e.g. `work_mode` must be on-site / hybrid / remote).
- Missing information (a posting that does not name a city) is stored as `NULL`, not as a fake value.
- The view `v_postings` holds the "reachable" logic in one place instead of repeating it in every query:
  `1` = remote or in NRW, `0` = too far, `NULL` = unknown (on-site/hybrid without a city).
  Unknown postings are shown as "check location" instead of being silently counted as too far.

## Questions answered with SQL ([`sql/queries.sql`](sql/queries.sql))

| # | Question | SQL used |
|---|----------|----------|
| 1 | Most requested skills (required vs nice-to-have) | `JOIN`, `GROUP BY`, conditional `SUM` |
| 2 | Most important skill categories | window function `RANK() OVER` |
| 3 | English vs German postings (%) | `SUM(COUNT(*)) OVER ()` |
| 4 | Which jobs are reachable from Düsseldorf | view, `CASE`, `COALESCE`, `NULL` handling |
| 5 | The #1 skill in each job field | CTE + `ROW_NUMBER() OVER (PARTITION BY ...)` |
| 6 | Skills near me vs elsewhere | pivot with conditional `SUM`, `HAVING` |
| 7 | What should I learn next? | anti-join `LEFT JOIN ... IS NULL`, weighted priority |
| 8 | Weighted match score per posting | CTE, `CASE` inside aggregates |
| 9 | Application funnel | `GROUP BY` |

### Weighted match score

Required skills count **2 points**, nice-to-have skills **1 point**:

```
weighted_match = points of the skills I have / total points of the posting
```

Example: a posting needs Python (required) and Docker (nice-to-have). I have Python → 2 / 3 = **67 %**.
The score measures **skill overlap** with what the posting lists, not how qualified someone is overall
(it ignores soft skills, experience level and how deeply a skill is known).

## Findings so far

- **Python** (14 postings) and **SQL** (9) are the most requested skills; Python is required in 8 of them.
- About **half** of the postings are in English, and most of them are reachable from Düsseldorf.
- In jobs I can reach, my biggest gaps are **Agile, APIs, Azure and TypeScript** (see `learn_next`).
- IT-support roles far away ask mostly for Microsoft 365 / ITSM; jobs in NRW lean towards Python, SQL and data.

## Skill extraction

`src/skills.py` detects ~80 skills in German and English job descriptions with keyword/regex matching:

- whole-word matching, so `Java` is not found inside `JavaScript` and `C` is not found in `C++`
- synonyms: `GCP` → Google Cloud, `Terraform` → Infrastructure as Code, `Datenbank` → Databases
- **context**: a skill counts as nice-to-have when its sentence contains a marker
  (`ideally`, `a plus`, `von Vorteil`, `wünschenswert`, ...) or when it is listed under a section
  header such as `Nice to have:`; if a skill appears both ways, required wins
- skills in `Benefits` / `Wir bieten` / `About us` sections are ignored ("Linux laptop" is not a requirement)
- everyday words stay out: `React`, `REST` and `Exchange` only count in their tech sense
  (case-sensitive / in context), so "react quickly" or "the rest of the team" are not skills

Limits: keyword matching cannot understand every phrasing, so a reviewer still checks the result
(`--dry-run` shows what was detected before saving). `add_posting.py` refuses duplicates
(same company + title, or same URL) and stops with a clear message if `jobs.db` has not been built yet.

## How to run

```bash
pip install -r requirements.txt
python src/load.py        # build jobs.db from the CSV files
python src/analyze.py     # run all queries, save charts + output/report.html
python -m pytest          # 14 tests: extractor, database integrity, every query, scoring, add_posting
```

Add a new posting (paste the description into a text file first):

```bash
python src/add_posting.py --company "Example GmbH" --title "Working Student Data" \
    --city Köln --region NRW --work-mode hybrid --language English \
    --field "Data & Analytics" --url https://... --text posting.txt --dry-run
```

Remove `--dry-run` to save it. Edit `data/my_skills.csv` to update your own skills.

## Project structure

```
data/      postings.csv, my_skills.csv     raw data
sql/       schema.sql                      tables, constraints, indexes, view
           queries.sql                     9 named analysis queries
src/       load.py                         CSV -> SQLite
           skills.py                       skill catalogue + context-aware extractor
           analyze.py                      runs queries, charts, HTML report
           add_posting.py                  add a posting from a pasted description
tests/     test_project.py                 pytest
output/    top_skills.png, learn_next.png, report.html
```

## Next steps

- grow the dataset to 50–100 postings
- track application outcomes (reply / interview / rejection) in a separate `applications` table
