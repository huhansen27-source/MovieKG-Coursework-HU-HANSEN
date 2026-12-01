# Task 1 Baseline

This directory preserves the structured graph before text enrichment.

## Baseline files

- `movies_nodes.csv`: `tconst`, `title`, `year`, `genres`.
- `persons_nodes.csv`: `nconst`, `name`, `birthYear`.
- `movie_person_edges.csv`: `tconst`, `nconst`, `role`.
- `baseline_manifest.json`: actual counts, SHA-256 checksums, export metadata.
- `reimport_verification.json`: graph counts and creation counters from a repeated import.

IMDb IDs and the direction `(:Person)-[:PARTICIPATED_IN]->(:Movie)` are preserved.
Blank optional values represent missing properties. The export covers the application
schema above; it is not a full Neo4j DBMS backup.

## Connection

Run commands from the project root. Use the existing Python environment with the
`neo4j` package installed. Set `NEO4J_PASSWORD` locally or enter the password when
prompted. Do not commit credentials. Optional connection settings are `--uri`,
`--user`, and `--database`, or `NEO4J_URI`, `NEO4J_USER`, `NEO4J_DATABASE`.
Defaults: `bolt://127.0.0.1:7687`, user `neo4j`, database `neo4j`.

## Export

```powershell
python scripts/export_task1.py
```

Pause graph writes during export. Counts are checked before and after, but the
export is not a transactional snapshot. Existing baseline files are protected:
choose a new `--output-dir` for another snapshot.

## Rebuild or reimport

Start an empty database to rebuild the baseline, or reimport into the existing
database to check idempotence:

```powershell
python scripts/import_structured.py --data-dir outputs/task1 --report outputs/task1/reimport_verification.json
```

Expected repeated-import result: zero nodes/relationships created and unchanged
before/after counts. Unique constraints protect IMDb IDs. Relationship MERGE uses
the person ID, movie ID and role. Unrelated data is retained, and existing duplicate
relationships are not removed. Missing endpoints roll back the current batch;
earlier committed batches remain and can be safely reprocessed.

The original project CSV headers (`primaryTitle`, `startYear`, `primaryName`,
`category`) are also supported:

```powershell
python scripts/import_structured.py --data-dir .
```

The original source CSV can contain records whose endpoints are absent from the
node files. Such batches fail explicitly. The exported baseline contains only
relationships actually present in Neo4j and should be used for exact rebuilding.

## Empty-database acceptance test

The acceptance test uses a separate local database named `task1-rebuild-check`.
The original `neo4j` database remains available to the application. Creating
additional databases requires a Neo4j edition that supports multiple databases;
the tested local installation is Enterprise 2026.10.0. On a different installation,
create a separate empty local instance and pass its URI and database name instead.

Create a NEW database using Desktop or run this administrative Cypher against
`system` (do not reuse a populated database):

```cypher
CREATE DATABASE `task1-rebuild-check` WAIT 30 SECONDS;
```

Then run from the project root:

```powershell
python scripts/import_structured.py --database task1-rebuild-check --data-dir outputs/task1 --report outputs/task1/empty_database_import.json
python scripts/verify_task1_rebuild.py --database task1-rebuild-check --import-report outputs/task1/empty_database_import.json --report outputs/task1/empty_database_verification.json
```

Use `NEO4J_PASSWORD` or the interactive password prompt. Verification checks the
zero-count starting state recorded by the importer, created-node/relationship
counters, final counts, unique IMDb constraints, every exported property and
relationship, baseline checksums, and a sample movie query. Blank optional CSV
values and absent graph properties are equivalent in this portable format.

Evidence files:

- `empty_database_initial_state.json`: confirmed empty database before import.
- `empty_database_import.json`: actual import counters and before/after counts.
- `empty_database_verification.json`: full-content comparison and acceptance result.

The rebuilt database is retained for inspection. It is independent of the original
application database. The application still uses `neo4j` by default.
