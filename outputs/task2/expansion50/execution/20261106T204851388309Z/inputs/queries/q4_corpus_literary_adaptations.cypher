// Supplementary Q4: all directors, restricted to the formal 50-film manifest.
// Parameter movie_ids: IMDb IDs from corpus_manifest_50.csv.
MATCH (director:Person)-[credit:PARTICIPATED_IN]->(m:Movie)-[a:BASED_ON]->(w:Work)
WHERE m.tconst IN $movie_ids AND m.year >= 2020 AND m.year <= 2025
  AND credit.role = 'director' AND w.kind = 'novel'
  AND a.status = 'accepted' AND a.evidence_id IS NOT NULL
RETURN DISTINCT director.nconst AS director_id, director.name AS director_name,
  m.tconst AS movie_id,m.title AS movie_title,m.year AS year,
  w.work_id AS work_id,w.title AS work_title,w.author AS author,a.evidence_id AS evidence_id
ORDER BY director_id,year,movie_id,work_id,evidence_id;
