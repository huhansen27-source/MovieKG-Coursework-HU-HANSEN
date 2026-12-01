# Task 1 Graph Audit

Database: neo4j. Read-only. Overall: FAIL.

| Type | CSV rows | Importable distinct keys | Graph rows | Source-only | Graph-only |
| --- | ---: | ---: | ---: | ---: | ---: |
| Movie | 123293 | 123293 | 123293 | 0 | 0 |
| Person | 745175 | 745175 | 745175 | 0 | 0 |
| PARTICIPATED_IN | 1554278 | 1538570 | 1538570 | 265 | 0 |

## Integrity checks

- duplicate_movie_id_groups: 0 violations.
- duplicate_person_id_groups: 0 violations.
- movies_missing_id_or_title: 1 violations.
- persons_missing_id_or_name: 1 violations.
- invalid_participation_endpoints: 0 violations.
- duplicate_participation_groups: 0 violations.
- participation_missing_role: 0 violations.

## Count explanation

preprocess.py retains titleType=movie and startYear>=2020; selects principal credits for those movies; selects people referenced by those credits. These are filtered CSV counts, not full IMDb counts. People are not filtered by birth year.

- Movie: Distinct source records match graph records; missing optional/required values are checked separately.
- Person: Distinct source records match graph records; missing optional/required values are checked separately.
- PARTICIPATED_IN: CSV rows minus repeated (person,movie,role) keys minus distinct keys with absent source endpoints exactly equal graph edges. Source-only records are precisely the absent-endpoint keys.

## Source issues

Source edge rows with absent endpoints: 266; distinct keys: 265. See source_edges_missing_endpoints.csv. These omissions are explained, not repaired.
Missing titles/names remain null to preserve source fidelity. No facts are invented; required-field quality checks remain FAIL until a documented correction or explicit missing-value policy is adopted.
{"Movie": [{"id": "tt37879948", "title": null}], "Person": [{"id": "nm16712594", "name": null}]}

Unknown optional birth years are permitted. Duplicate participation means the same Person, Movie and role; different roles are valid. Neo4j cannot have relationships without physical endpoints; labels and direction are checked.

Run with graph writers stopped. Stable counts cannot rule out concurrent property edits. Sources are filtered project CSVs, not the unavailable full IMDb TSV snapshot.

Full hashes, constraints and mismatch samples: graph_check.json.
