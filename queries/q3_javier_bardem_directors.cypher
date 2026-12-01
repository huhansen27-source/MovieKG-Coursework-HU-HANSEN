// Q3. Find Javier Bardem's collaborating directors and shared films, 2020–2025.

MATCH (actor:Person {nconst: 'nm0000849'})-[acting:PARTICIPATED_IN]->(m:Movie)
      <-[directing:PARTICIPATED_IN]-(director:Person)

WHERE acting.role IN ['actor', 'actress'] AND directing.role = 'director'
      AND m.year >= 2020 AND m.year <= 2025 AND actor.nconst <> director.nconst

RETURN DISTINCT actor.nconst AS actor_id, actor.name AS actor_name,
       director.nconst AS director_id, director.name AS director_name,
       m.tconst AS movie_id, m.title AS movie_title, m.year AS year
ORDER BY year, movie_id, director_id;
