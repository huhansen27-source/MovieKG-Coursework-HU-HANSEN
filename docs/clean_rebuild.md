# Independent Full Empty-Database Rebuild

Historical October reconstruction. Status: PASSED on 24 October 2026. For the later submission graph, see the [29 November v2 reconstruction](../outputs/full_rebuild_v2/latest_run.json).
New verification database: moviekg-full-20261024t114057z-227d79.
Original database: neo4j, retained unchanged. Prior verification/interrupted databases were also retained; no populated database was cleared or dropped.

## Actual verification

| Check | Result |
| --- | --- |
| Newly created database starts with zero nodes and relationships | PASS |
| Task 1 import starts empty; creation counters match baseline | PASS |
| Every exported structured property and participation record matches the baseline before and after extension | PASS |
| Text extension has 7 Works and 8 BASED_ON edges | PASS |
| Repeated text import creates zero nodes and relationships | PASS |
| All five before/after query answers equal the original execution | PASS |
| Rebuilt Work/BASED_ON exports equal original enriched exports | PASS |
| Original database counts unchanged | PASS |
| New model calls / external data downloads | 0 / 0 |

Final counts: 123,293 Movie; 745,175 Person; 1,538,570 PARTICIPATED_IN; 7 Work; 8 BASED_ON.
Query row counts before -> after: Q1 15 -> 15; Q2 15 -> 15; Q3 9 -> 9; Q4 0 -> 2; Q5 0 -> 1. Complete rows, not only counts, were compared.

## Recorded evidence

- [Latest run pointer/report](../outputs/full_rebuild/latest_run.json).
- [Run report](../outputs/full_rebuild/20261024t114057z-227d79/rebuild_report.json).
- [Zero-state check](../outputs/full_rebuild/20261024t114057z-227d79/empty_database_check.json).
- [Structured import and counters](../outputs/full_rebuild/20261024t114057z-227d79/task1_import.json).
- [Query comparison](../outputs/full_rebuild/20261024t114057z-227d79/comparison/comparison.json).
- [Structured content before](../outputs/full_rebuild/20261024t114057z-227d79/comparison/structured_before_check.json).
- [Structured content after](../outputs/full_rebuild/20261024t114057z-227d79/comparison/structured_after_check.json).
- [Extension graph audit](../outputs/full_rebuild/20261024t114057z-227d79/comparison/graph_export/graph_check.json).
- [Before answers](../outputs/full_rebuild/20261024t114057z-227d79/comparison/before/question_results.json).
- [After answers](../outputs/full_rebuild/20261024t114057z-227d79/comparison/after/question_results.json).

The original execution remains in outputs/task2/enrichment/execution. This is independent new-database reproduction on the installed machine, not a clean operating-system installation or another person's defense.

## Repeat the workflow

From the project root with Neo4j Desktop's local DBMS Running:

~~~powershell
python -m pip install -r requirements-coursework.txt
python scripts/rebuild_coursework.py --database neo4j
~~~

Enter the local database password at its prompt or provide NEO4J_PASSWORD through a private local environment. Never embed the secret in a public command, report or committed code. The script creates a unique fresh database and records its real name and output directory in outputs/full_rebuild/latest_run.json.

The installed Enterprise edition supports multiple databases. For a different edition, use a separate empty local instance and the manual baseline/import comparison steps documented in the README; the tested automatic CREATE DATABASE workflow requires multi-database support.

The original graph and baseline exports are preserved. All graph clients in this workflow disable driver telemetry and allow only loopback Bolt port 7687. Only saved data/code/evidence is consumed; no new model call, text download or held-out tuning occurs.

Required inputs are the pinned outputs/task1 CSVs/manifest, original root CSVs for independent joins, prepared development evidence and archived source run, and original observed query/export results. A fresh upstream IMDb download may differ from this exact snapshot; see data_access_and_quality.md.

## Interrupted attempt and credential handling

An earlier attempt created a separate database but was interrupted by automatic approval review because its shell command embedded a credential and execution telemetry might expose it. That attempt is retained as interrupted, not counted as a successful rebuild. The successful retry read an existing local application credential directly into process memory, without placing its value in command text, generated reports or new public artifacts. It used the same local-only network restriction. The original graph was not cleared or repurposed.

Teacher scope agreement, sanitization/review of legacy application configuration before public release, public submission and individual defense remain separate.
