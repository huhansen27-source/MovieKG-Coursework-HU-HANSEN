# Task 1 Data Quality Findings

## Exact relationship reconciliation

The original project-root movie_person_edges.csv contains 1,554,278 rows. There are 1,538,835 distinct (person ID, movie ID, role) keys, so 15,443 rows repeat an existing key. Of those distinct keys, 265 reference an endpoint absent from the source node CSVs. These account for 266 raw source rows because one invalid key is repeated.

1,554,278 raw rows - 15,443 repeated-key rows - 265 distinct absent-endpoint keys = 1,538,570 graph relationships.

The audit compares the entire source-only set with the absent-endpoint set. Matching this equation alone is insufficient; the sets must match too. Original import transaction logs are unavailable, so this is a current data reconciliation, not a claim that historical transaction logs were inspected.

The 265 absent-endpoint keys are retained in source_edges_missing_endpoints.csv, with source record numbers and missing-person/movie flags. They are not relationships with dangling endpoints inside Neo4j. Neo4j relationships always have physical endpoints.

## Required display fields missing in both source and graph

| Type | ID | Original CSV record | Missing field | Treatment |
| --- | --- | ---: | --- | --- |
| Movie | tt37879948 | 106231 | primaryTitle / title | Preserve null and flag for review |
| Person | nm16712594 | 409367 | primaryName / name | Preserve null and flag for review |

These are existing source omissions, not import property mismatches. Do not infer a title or person's name from the ID. Obtain an attributable correction before changing the baseline, or explicitly document and agree a missing-value policy. Optional birthYear values may legitimately remain null.

## Acceptance interpretation

Import fidelity and data quality are different conclusions. The baseline can reproduce the supplied filtered data and still contain source-quality issues. A strict audit should keep an overall FAIL while missing required display fields and source endpoint omissions remain. Do not replace that result with PASS merely because Q1-Q3 return expected answers.

The default import_structured.py source is the exported outputs/task1 baseline, which has already passed empty-database reconstruction. Its strict endpoint handling rejects absent endpoints if importing the original project-root CSVs directly. To use the original CSVs for a new import, first produce a separately documented cleaned edge file, retaining exclusions and duplicate counts; do not silently overwrite the originals or immutable baseline exports.

## Review status

The 30-fact comparison worksheet covers ordinary selected records and reports exact source-versus-graph agreement. The human reviewer approved all 30 comparisons on 24 October 2026. See [manual review metadata](manual_review_metadata.json). This issue log and the automated missing-property samples cover the known exceptions separately. Neither automated agreement nor these checks establish external factual truth or complete IMDb coverage.
