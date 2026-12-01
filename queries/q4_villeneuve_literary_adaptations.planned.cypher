// Task 2 PLAN ONLY. Work and BASED_ON are not implemented in the Task 1 baseline.
// Contract: docs/schema.md, version 1.0.0. Evidence resolves in local provenance files.
MATCH (director:Person {nconst: 'nm0898288'})-[credit:PARTICIPATED_IN]->(m:Movie)
      -[adaptation:BASED_ON]->(w:Work)
WHERE credit.role = 'director' AND m.year >= 2020 AND m.year <= 2025
      AND w.kind = 'novel' AND adaptation.status = 'accepted'
      AND adaptation.evidence_id IS NOT NULL
RETURN DISTINCT director.nconst AS director_id, director.name AS director_name,
       m.tconst AS movie_id, m.title AS movie_title, m.year AS year,
       w.work_id AS work_id, w.title AS work_title, w.author AS author,
       adaptation.evidence_id AS evidence_id
ORDER BY year, movie_id, work_id, evidence_id;
