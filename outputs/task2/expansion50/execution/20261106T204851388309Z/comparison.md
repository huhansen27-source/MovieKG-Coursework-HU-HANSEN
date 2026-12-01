# Verified 50-film development-fact integration

Student: HU HANSEN. Execution: 20261106T204851388309Z. Database: neo4j.

The formal corpus manifest has 50 films: 30 development and 20 evaluation. This run imports 13 human-approved development adaptation facts about 12 novel identities; it does not complete the expanded evaluation.

## Graph counts

| Element | Before | After |
| --- | ---: | ---: |
| Movie | 123,293 | 123,293 |
| Person | 745,175 | 745,175 |
| PARTICIPATED_IN | 1,538,570 | 1,538,570 |
| Work | 7 | 19 |
| BASED_ON | 8 | 21 |

The first import created 12 Work nodes and 13 BASED_ON relationships. A repeat import created zero nodes and zero relationships. Movie, Person and PARTICIPATED_IN contents match every original snapshot record before and after.

## Original five fixed queries

| Question | Before rows | After rows |
| --- | ---: | ---: |
| Q1 | 15 | 15 |
| Q2 | 15 | 15 |
| Q3 | 9 | 9 |
| Q4 | 2 | 2 |
| Q5 | 1 | 1 |

These before counts describe the previously enriched graph, not an empty Task 1 graph. The fixed Q4 still selects Denis Villeneuve and the fixed Q5 still selects Dune; their unchanged answers are expected.

## Supplementary corpus-wide queries

| Query | Before rows | After rows |
| --- | ---: | ---: |
| Q4_all_corpus_directors | 8 | 23 |
| Q5_all_corpus_shared_works | 1 | 2 |

Q4 returns director/movie/novel paths, not unique movies. Distinct supported films increase from 8 to 21. Multiple directors can produce several rows for a film.

For example, Guillermo del Toro has supported paths through Pinocchio to The Adventures of Pinocchio, and through Frankenstein to Frankenstein. Director credits come from IMDb; adaptation facts come from the reviewed text.

Q5 now returns these unordered pairs:

- Dune: Part One + Dune: Part Two -> Dune (Frank Herbert).
- Guillermo del Toro's Pinocchio + Pinocchio -> The Adventures of Pinocchio (Carlo Collodi).

Each Q5 result retains the principal staff for both movies. Independent joins against the source credit CSV validate the Q4 paths and Q5 staff; shared-work evidence validates the Q5 pairs.

## Provenance and verification

The graph retains evidence passage IDs, source text/URLs/hashes/attribution, human reviewer and review date, method, development split and import run ID for each new relation. The reviewed novel identities use title, author, year and saved source context; a title alone is not a merge key.

The method is AI-assisted drafting followed by human-confirmed development curation. These facts are not presented as predictions from the frozen extractors, and they do not measure held-out accuracy.

Original frozen inputs, methods and 28 locked prediction artifacts pass verification after integration. No new evaluation prose was collected or imported.

Execution artifacts: `outputs/task2/expansion50/execution/20261106T204851388309Z/` (before/after CSV and JSON, graph snapshots, import receipt, full structured-content checks, comparison.json and archived inputs).

## Remaining work

The 50-film expansion still requires completion of its text corpus, separate automatic extraction runs, any planned LLM comparison, additional human annotation, independent new evaluation, and a clean empty-database rebuild of the extension. Historical 25-film metrics remain unchanged.

The earlier attempt was blocked by automatic approval review of an unexpected telemetry request. After the user configured the documented PowerShell opt-out and restarted the execution application, the new process inherited the opt-out and this run completed. This does not establish that PowerShell was the exclusive cause of the earlier request.
