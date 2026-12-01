# Task 1 Query Results

These queries were re-executed against neo4j. The run timestamp and graph counts are recorded in question_results.json. Results cover the supplied IMDb-derived principal-credit snapshot, not all end credits or all historical IMDb revisions.

| Question | Query file | CSV | Result |
| --- | --- | --- | --- |
| Q1 | queries/q1_dune_cast_and_crew.cypher | q1_results.csv | 15 person-role rows; 14 distinct people |
| Q2 | queries/q2_dune_shared_people.cypher | q2_results.csv | 15 shared people |
| Q3 | queries/q3_javier_bardem_directors.cypher | q3_results.csv | 9 actor/director/film combinations; 8 films; 8 directors |

## Q1 Dune Part One principal cast and crew

Filters movie tt1160419 to actor, actress, director and writer categories. Denis Villeneuve appears with both director and writer roles, explaining why there are 15 rows for 14 people. Frank Herbert's writer category is a source credit and does not establish that he wrote the screenplay. IDs and distinct person-role pairs determine the answer.

## Q2 Shared personnel of the two Dune films

Traverses Movie <- Person -> Movie, joining tt1160419 and tt15239678 on the same IMDb person ID. Returns one row per shared person and preserves each film's role list independently. The 15 shared people include principal categories beyond Q1's selected acting/directing/writing categories, so its population differs from Q1. This is a two-edge domain query.

## Q3 Javier Bardem and directors through films

Traverses actor nm0000849 -> Movie <- Director and restricts dataset years to 2020-2025. Denis Villeneuve connects through both Dune films. Lyle, Lyle, Crocodile contributes separate rows for its two directors. Repeated directors across films and co-directors explain why combination, film and director counts differ. The snapshot includes F1: The Movie dated 2025. These are dataset years, not claims about present release schedules or complete filmographies.

## Verification and CSV conventions

The independently rerun source-CSV joins in source_csv_question_checks.json confirm Q1 person-role rows, Q2 intersections and both role lists, and Q3 director/movie pairs and movie metadata. The timestamp is recorded in that file; this remains an automated check, not human review. The full graph audit in ../checks provides a fresh exact source/graph comparison.

CSV list-valued cells contain JSON arrays, not separate rows; normal CSV quoting applies. Run scripts/run_task1_questions.py to regenerate outputs, then scripts/check_task1_questions.py for the independent source checks. Q4 and Q5 remain Task 2 planned queries and are not part of these results.


