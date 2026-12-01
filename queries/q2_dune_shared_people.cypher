// Q2. Find shared people and their roles in both Dune films.

MATCH (m1:Movie {tconst: 'tt1160419'})<-[r1:PARTICIPATED_IN]-(p:Person)
      -[r2:PARTICIPATED_IN]->(m2:Movie {tconst: 'tt15239678'})

WITH m1, m2, p, r1.role AS role1, r2.role AS role2
ORDER BY role1, role2

RETURN p.nconst AS person_id, p.name AS person_name,
       m1.tconst AS first_movie_id, m1.title AS first_movie,
       collect(DISTINCT role1) AS first_movie_roles,
       m2.tconst AS second_movie_id, m2.title AS second_movie,
       collect(DISTINCT role2) AS second_movie_roles
ORDER BY person_id;
