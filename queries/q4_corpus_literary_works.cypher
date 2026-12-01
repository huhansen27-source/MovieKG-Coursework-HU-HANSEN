// Corpus Q4. Return accepted director–movie–literary work paths in the 50-film roster.

MATCH (director:Person)-[credit:PARTICIPATED_IN]->(m:Movie)-[a:BASED_ON]->(w:Work)

WHERE m.tconst IN $movie_ids AND m.year >= 2020 AND m.year <= 2025
  AND credit.role = 'director' AND w.kind IN ['novel', 'poem']
  AND a.status = 'accepted' AND a.evidence_id IS NOT NULL

RETURN DISTINCT director.nconst AS director_id, director.name AS director_name,
  m.tconst AS movie_id, m.title AS movie_title, m.year AS year,
  w.work_id AS work_id, w.title AS work_title, w.kind AS work_kind,
  w.author AS author, w.author_status AS author_status,
  a.evidence_id AS evidence_id, a.relation_type AS relation_type
ORDER BY director_id, year, movie_id, work_id;
