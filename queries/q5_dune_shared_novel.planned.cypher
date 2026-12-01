// Task 2 PLAN ONLY. Do not insert expected answers to make this query succeed.
// Contract: docs/schema.md, version 1.0.0. Work ID is project-local, not an external catalog ID.
MATCH (m1:Movie)-[a1:BASED_ON]->(w:Work {work_id: 'work:frank-herbert:dune'})
      <-[a2:BASED_ON]-(m2:Movie)
WHERE m1.tconst < m2.tconst AND m1.year >= 2020 AND m1.year <= 2025
      AND m2.year >= 2020 AND m2.year <= 2025 AND w.kind = 'novel'
      AND a1.status = 'accepted' AND a2.status = 'accepted'
      AND a1.evidence_id IS NOT NULL AND a2.evidence_id IS NOT NULL
CALL {
  WITH m1
  MATCH (p:Person)-[r:PARTICIPATED_IN]->(m1)
  WITH p, r ORDER BY p.nconst, r.role
  RETURN collect(DISTINCT {person_id: p.nconst, name: p.name, role: r.role}) AS first_movie_staff
}
CALL {
  WITH m2
  MATCH (p:Person)-[r:PARTICIPATED_IN]->(m2)
  WITH p, r ORDER BY p.nconst, r.role
  RETURN collect(DISTINCT {person_id: p.nconst, name: p.name, role: r.role}) AS second_movie_staff
}
RETURN DISTINCT w.work_id AS work_id, w.title AS work_title, w.author AS author,
       m1.tconst AS first_movie_id, m1.title AS first_movie,
       m2.tconst AS second_movie_id, m2.title AS second_movie,
       first_movie_staff, second_movie_staff,
       a1.evidence_id AS first_evidence_id, a2.evidence_id AS second_evidence_id
ORDER BY first_movie_id, second_movie_id;
