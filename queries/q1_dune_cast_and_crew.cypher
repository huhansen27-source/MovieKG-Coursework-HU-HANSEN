// Q1. List actors, directors, and writers credited in Dune: Part One.

MATCH (p:Person)-[r:PARTICIPATED_IN]->(m:Movie {tconst: 'tt1160419'})

WHERE r.role IN ['actor', 'actress', 'director', 'writer']

RETURN m.tconst AS movie_id, m.title AS movie_title, m.year AS year,
       p.nconst AS person_id, p.name AS person_name, r.role AS role
ORDER BY role, person_id;
