import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from analyze import load_queries  # noqa: E402
from load import build_database   # noqa: E402
from skills import extract_skills, extract_skills_detailed  # noqa: E402


@pytest.fixture
def con(tmp_path):
    return build_database(db_path=tmp_path / "test.db")


# ---------- skill extractor ----------

def test_extract_finds_skills_in_german_and_english():
    text = "Erste Kenntnisse in Python oder PowerShell, Microsoft Azure und CI/CD. Know-how in Power BI."
    assert set(extract_skills(text)) >= {"Python", "PowerShell", "Azure", "CI/CD", "Power BI"}


def test_extract_avoids_false_matches():
    found = extract_skills("We use JavaScript and C++ with GitHub Actions.")
    assert "Java" not in found      # 'java' inside 'javascript'
    assert "C" not in found         # C++ is not C
    assert "GitHub" not in found    # only GitHub Actions
    assert "GitHub Actions" in found


def test_nice_to_have_detected_by_sentence_marker():
    text = "You have good Python and SQL skills. Experience with Docker is a plus."
    d = extract_skills_detailed(text)
    assert d["required"] == ["Python", "SQL"]
    assert d["nice_to_have"] == ["Docker"]


def test_nice_to_have_detected_by_german_marker():
    d = extract_skills_detailed("Sehr gute SQL-Kenntnisse. Idealerweise erste Erfahrung mit Power BI.")
    assert "SQL" in d["required"]
    assert "Power BI" in d["nice_to_have"]


def test_nice_to_have_section_header():
    text = "Your profile:\n- Python\n- Git\nNice to have:\n- Kubernetes\n- Terraform\nWhat we offer:\n- Linux laptop"
    d = extract_skills_detailed(text)
    assert set(d["required"]) == {"Python", "Git"}      # "Linux laptop" is a benefit, not a skill
    assert set(d["nice_to_have"]) == {"Kubernetes", "Infrastructure as Code"}


def test_benefit_sections_are_ignored():
    text = "Dein Profil:\n- SQL\nWir bieten:\n- Bonus und Python-Schulungen\nBenefits\n- Docker workshops"
    d = extract_skills_detailed(text)
    assert d == {"required": ["SQL"], "nice_to_have": []}


def test_common_words_are_not_skills():
    found = extract_skills("You react quickly, handle the rest of the work and exchange ideas with the team.")
    assert not {"React", "APIs", "Exchange"} & set(found)
    found = extract_skills("Experience with React, REST APIs and Microsoft Exchange.")
    assert {"React", "APIs", "Exchange"} <= set(found)


def test_required_wins_over_nice():
    d = extract_skills_detailed("Python is required. Python 3.12 would be a plus.")
    assert "Python" in d["required"] and "Python" not in d["nice_to_have"]


# ---------- database & queries ----------

def test_database_integrity(con):
    assert con.execute("SELECT COUNT(*) FROM postings").fetchone()[0] >= 30
    # every posting has at least one skill
    orphans = con.execute(
        "SELECT COUNT(*) FROM postings WHERE id NOT IN (SELECT posting_id FROM posting_skills)"
    ).fetchone()[0]
    assert orphans == 0
    # no skill ended up without a known category
    assert con.execute("SELECT COUNT(*) FROM skills WHERE category = 'Other'").fetchone()[0] == 0


def test_every_query_runs_and_returns_rows(con):
    for name, sql in load_queries().items():
        assert con.execute(sql).fetchall(), f"query '{name}' returned no rows"


def test_weighted_match_between_0_and_100(con):
    for row in con.execute(load_queries()["match_score"]):
        assert 0 <= row[-1] <= 100


def test_weighted_match_counts_required_double(con):
    # posting where I have the 1 required skill but miss 1 nice-to-have -> 2 of 3 points = 67 %
    cur = con.cursor()
    from load import insert_posting
    insert_posting(cur, {"company": "Test GmbH", "title": "Test role", "work_mode": "remote",
                         "language": "English", "required_skills": "Python", "nice_to_have": "Docker"})
    rows = {r[1]: r[-1] for r in con.execute(load_queries()["match_score"])}
    assert rows["Test role"] == 67


def test_unknown_location_is_not_counted_as_too_far(con):
    from load import insert_posting
    insert_posting(con.cursor(), {"company": "Test GmbH", "title": "No city given", "work_mode": "on-site",
                                  "language": "German", "required_skills": "SQL"})
    assert con.execute("SELECT reachable FROM v_postings WHERE title = 'No city given'").fetchone()[0] is None
    labels = {r[1]: r[-1] for r in con.execute(load_queries()["reachable"])}
    assert labels["No city given"] == "check location"


def test_add_posting_rejects_duplicates(con):
    from add_posting import find_duplicate
    company, title = con.execute("SELECT company, title FROM v_postings LIMIT 1").fetchone()
    assert find_duplicate(con, company.upper(), title, "") is not None
    assert find_duplicate(con, "Brand New GmbH", "Some other role", "") is None
