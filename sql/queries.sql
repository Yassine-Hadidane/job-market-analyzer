-- name: top_skills
-- Q1. Which skills are requested most often?  (JOIN + GROUP BY + conditional SUM)
SELECT s.name AS skill, s.category,
       COUNT(*)                     AS postings,
       SUM(ps.required)             AS as_required,
       COUNT(*) - SUM(ps.required)  AS as_nice_to_have
FROM posting_skills ps
JOIN skills s ON s.id = ps.skill_id
GROUP BY s.id
ORDER BY postings DESC, as_required DESC, skill
LIMIT 12;

-- name: categories
-- Q2. Which skill categories matter most?  (window function RANK)
SELECT s.category,
       COUNT(*) AS mentions,
       RANK() OVER (ORDER BY COUNT(*) DESC) AS rank
FROM posting_skills ps
JOIN skills s ON s.id = ps.skill_id
GROUP BY s.category;

-- name: language_share
-- Q3. English vs German postings, overall and among jobs I can reach  (SUM() OVER ())
SELECT language,
       COUNT(*)                                          AS postings,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS percent,
       COALESCE(SUM(reachable), 0)                       AS reachable_from_duesseldorf,
       SUM(reachable IS NULL)                            AS location_unknown
FROM v_postings
GROUP BY language
ORDER BY postings DESC;

-- name: reachable
-- Q4. Which postings can I actually do from Düsseldorf?  (CASE + NULL handling, uses the view;
--     the rule itself lives only in v_postings, this query just labels it)
SELECT company, title,
       COALESCE(city, 'not stated')      AS city,
       COALESCE(work_mode, 'not stated') AS work_mode,
       CASE
         WHEN reachable IS NULL    THEN 'check location'
         WHEN reachable = 0        THEN 'no (too far)'
         WHEN work_mode = 'remote' THEN 'yes (remote)'
         ELSE 'yes (NRW)'
       END AS reachable
FROM v_postings
ORDER BY reachable DESC, company;

-- name: top_skill_per_field
-- Q5. The #1 skill in each job field  (ROW_NUMBER() OVER (PARTITION BY ...))
WITH ranked AS (
    SELECT p.field, s.name AS skill, COUNT(*) AS postings,
           ROW_NUMBER() OVER (PARTITION BY p.field ORDER BY COUNT(*) DESC, s.name) AS rn
    FROM posting_skills ps
    JOIN postings p ON p.id = ps.posting_id
    JOIN skills   s ON s.id = ps.skill_id
    GROUP BY p.field, s.id
)
SELECT field, skill, postings
FROM ranked
WHERE rn = 1
ORDER BY postings DESC, field;

-- name: nrw_vs_rest
-- Q6. Do jobs near me ask for different skills than jobs elsewhere?  (pivot on the view)
SELECT s.name AS skill,
       SUM(v.reachable = 1) AS near_me,
       SUM(v.reachable = 0) AS elsewhere,
       SUM(v.reachable IS NULL) AS location_unknown
FROM posting_skills ps
JOIN v_postings v ON v.id = ps.posting_id
JOIN skills s     ON s.id = ps.skill_id
GROUP BY s.id
HAVING COUNT(*) >= 3
ORDER BY near_me DESC, skill;

-- name: learn_next
-- Q7. What should I learn next?  Missing skills in jobs I can reach,
--     required mentions count double.  (anti-join: LEFT JOIN ... IS NULL)
--     Postings with unknown location (reachable IS NULL) are left out on purpose:
--     Q4 lists them as 'check location' so they can be fixed in the data.
SELECT s.name AS skill, s.category,
       SUM(ps.required)                    AS required_in,
       COUNT(*) - SUM(ps.required)         AS nice_in,
       SUM(ps.required) * 2 + COUNT(*) - SUM(ps.required) AS priority
FROM posting_skills ps
JOIN v_postings v     ON v.id = ps.posting_id AND v.reachable = 1
JOIN skills s         ON s.id = ps.skill_id
LEFT JOIN my_skills m ON m.skill_id = ps.skill_id
WHERE m.skill_id IS NULL
GROUP BY s.id
ORDER BY priority DESC, skill
LIMIT 10;

-- name: match_score
-- Q8. Weighted match score: required skills count 2 points, nice-to-have 1 point.
--     It measures skill OVERLAP with the posting, not how qualified I am overall.
--     (CTE + weighted conditional aggregation)
WITH per_posting AS (
    SELECT ps.posting_id,
           SUM(ps.required)                                     AS required_total,
           SUM(CASE WHEN ps.required = 1 AND m.skill_id IS NOT NULL THEN 1 ELSE 0 END) AS required_have,
           SUM(CASE WHEN ps.required = 1 THEN 2 ELSE 1 END)     AS points_total,
           SUM(CASE WHEN m.skill_id IS NULL THEN 0
                    WHEN ps.required = 1 THEN 2 ELSE 1 END)     AS points_have
    FROM posting_skills ps
    LEFT JOIN my_skills m ON m.skill_id = ps.skill_id
    GROUP BY ps.posting_id
)
SELECT v.company, v.title,
       CASE v.reachable WHEN 1 THEN 'yes' WHEN 0 THEN 'no' ELSE 'check location' END AS reachable,
       pp.required_have || '/' || pp.required_total            AS required_skills,
       ROUND(100.0 * pp.points_have / pp.points_total)         AS weighted_match
FROM per_posting pp
JOIN v_postings v ON v.id = pp.posting_id
ORDER BY COALESCE(v.reachable, 0.5) DESC, weighted_match DESC, v.company;

-- name: funnel
-- Q9. My application funnel
SELECT status, COUNT(*) AS postings
FROM postings
GROUP BY status
ORDER BY postings DESC;
