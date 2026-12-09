-- Job Market Analyzer: database schema (SQLite)
-- Normalized design: a posting has many skills, a skill appears in many postings
-- -> many-to-many relation through the posting_skills table.

DROP VIEW  IF EXISTS v_postings;
DROP TABLE IF EXISTS posting_skills;
DROP TABLE IF EXISTS my_skills;
DROP TABLE IF EXISTS postings;
DROP TABLE IF EXISTS skills;
DROP TABLE IF EXISTS companies;

CREATE TABLE companies (
    id        INTEGER PRIMARY KEY,
    name      TEXT NOT NULL UNIQUE,
    industry  TEXT
);

CREATE TABLE postings (
    id                    INTEGER PRIMARY KEY,
    company_id            INTEGER NOT NULL REFERENCES companies(id),
    title                 TEXT NOT NULL,
    city                  TEXT,                -- NULL when the posting does not say
    region                TEXT,
    work_mode             TEXT CHECK (work_mode IN ('on-site', 'hybrid', 'remote')),  -- NULL = not stated
    language              TEXT CHECK (language IN ('German', 'English')),
    field                 TEXT,
    min_experience_years  INTEGER DEFAULT 0,
    date_seen             DATE,
    status                TEXT CHECK (status IN ('new', 'applied', 'skipped', 'maybe')),
    source_url            TEXT
);

CREATE TABLE skills (
    id        INTEGER PRIMARY KEY,
    name      TEXT NOT NULL UNIQUE,
    category  TEXT NOT NULL
);

-- required = 1 -> the posting demands the skill
-- required = 0 -> nice-to-have ("ideally", "a plus", "von Vorteil", ...)
CREATE TABLE posting_skills (
    posting_id  INTEGER NOT NULL REFERENCES postings(id) ON DELETE CASCADE,
    skill_id    INTEGER NOT NULL REFERENCES skills(id),
    required    INTEGER NOT NULL DEFAULT 1 CHECK (required IN (0, 1)),
    PRIMARY KEY (posting_id, skill_id)
);

-- Skills I already have (used for the skill-gap and match-score queries)
CREATE TABLE my_skills (
    skill_id  INTEGER PRIMARY KEY REFERENCES skills(id)
);

CREATE INDEX idx_postings_city   ON postings(city);
CREATE INDEX idx_posting_skills  ON posting_skills(skill_id);

-- A view = a saved query. Every posting with a "reachable from Düsseldorf" flag,
-- reused by several analysis queries:
--   1    = reachable (remote, or in NRW)
--   0    = too far
--   NULL = unknown (on-site/hybrid posting that does not name a city) -> check manually
CREATE VIEW v_postings AS
SELECT p.*,
       c.name AS company,
       c.industry,
       CASE
         WHEN p.work_mode = 'remote' THEN 1
         WHEN p.region = 'NRW'       THEN 1
         WHEN p.city IS NULL         THEN NULL
         ELSE 0
       END AS reachable
FROM postings p
JOIN companies c ON c.id = p.company_id;
