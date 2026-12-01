# Task 2 Graph Enrichment: Executed Results

Executed: 24 October 2026, original local database neo4j.
Status: COMPLETE for evidence-backed enrichment and five-question before/after comparison.
This report does not claim teacher approval, public GitHub submission or a completed individual defense.

## Connected graph and preservation

| Element | Before | After |
| --- | ---: | ---: |
| Movie | 123,293 | 123,293 |
| Person | 745,175 | 745,175 |
| PARTICIPATED_IN | 1,538,570 | 1,538,570 |
| Work | 0 | 7 |
| BASED_ON | 0 | 8 |

The new edges connect existing IMDb Movie nodes to literary Work nodes inside the original Task 1 graph. No Movie, Person or participation fact was modified. Every original exported property and directed participation relationship was compared with the baseline before and after the import; all three normalized content hashes matched. Known Task 1 source-quality exceptions remain unchanged and disclosed.

A second import created zero nodes and zero relationships. The importer uses a Work ID uniqueness constraint, rejects conflicting identities, atomically merges endpoint pairs and unions evidence IDs. Extension checks validate required properties, novel type, allowed endpoint labels/direction, pair uniqueness and every assertion/evidence reference.

## Imported facts and provenance

| Existing film | Novel | Author |
| --- | --- | --- |
| Dune: Part One (2021) | Dune | Frank Herbert |
| Dune: Part Two (2024) | Dune | Frank Herbert |
| The White Tiger (2021) | The White Tiger | Aravind Adiga |
| Enola Holmes (2020) | The Case of the Missing Marquess | Nancy Springer |
| The Pale Blue Eye (2022) | The Pale Blue Eye | Louis Bayard |
| Rebecca (2020) | Rebecca | Daphne du Maurier |
| News of the World (2020) | News of the World | Paulette Jiles |
| Where the Crawdads Sing (2022) | Where the Crawdads Sing | Delia Owens |

These are eight accepted development-run facts from 20261023T214715Z_e16c7667_improved. Each retains its immutable raw output, run ID, document ID, exact evidence/context spans, revision URL, resolved IDs and matching decision. Admission uses automatic identity/evidence guards plus assistant source inspection; it is not claimed as additional human gold annotation.

Two raw Work mentions, Rebecca and News of the World, extend into cast clauses. The full source passages still explicitly support the resolved novel adaptations. Those original outputs are retained unchanged, with a recorded caveat; the graph uses canonical registry identities, not the overlong raw phrase as its Work title.

The eight other candidates in this development run remain unresolved and were not imported. No held-out human reference fact or repaired evaluation prediction was used to add graph edges.

## Five questions: actual before and after

| Question | Before rows | After rows | Interpretation |
| --- | ---: | ---: | --- |
| Q1: selected Dune principal acting/directing/writing credits | 15 | 15 | Unchanged: 15 person-role rows, 14 people. |
| Q2: shared Dune personnel | 15 | 15 | Unchanged: 15 shared people, per-film roles retained. |
| Q3: Javier Bardem/director collaborations, 2020-2025 | 9 | 9 | Unchanged: 9 combinations across 8 films and 8 directors. |
| Q4: Denis Villeneuve's source-supported novel adaptations | 0 | 2 | Dune: Part One and Dune: Part Two, both adapting Dune. |
| Q5: different films sharing Frank Herbert's Dune and their staff | 0 | 1 | One unordered pair: the two Dune films, with 25 and 23 principal person-role entries respectively. |

Before Q4/Q5 returned no rows because the baseline did not represent novel adaptations. This is absence of supporting graph knowledge, not a negative factual conclusion about the films.

Q1-Q3 exactly match their saved Task 1 results. Q4 was checked independently by joining the accepted adaptation records with the original source director credits. Q5's pair was checked against the shared Work ID, and its staff lists were checked against original source CSV person-role pairs. All checks passed.

Q2 and Q3 traverse multiple domain relationships. Q4 follows director -> Movie -> Work and combines IMDb credits with a text-derived adaptation. Q5 connects two films through one novel and retrieves their structured participation records.

## Identity and evidence examples

Merged identity: the two Dune movie IDs independently resolve to work:frank-herbert:dune. They produce two distinct supported edges, not two duplicate literary works.

Separate records: The White Tiger film and The White Tiger novel share a title but remain different entity types and identifiers. Enola Holmes points to the specific novel The Case of the Missing Marquess, rather than merging the novel with its series.

Unresolved case: the A Man Called Otto development candidate is withheld because a relative clause may describe the earlier remade film. That uncertainty does not create a new BASED_ON edge. Other unresolved candidate decisions remain in prepared/all_candidate_decisions.jsonl.

A Q4 answer can be traced from Denis Villeneuve's IMDb director credit to an existing Dune movie ID, then through its assertion and evidence ID to a saved versioned passage naming Frank Herbert's novel. Exact trace objects are saved in execution/q4_evidence_trace.json.

## Evidence files and reconstruction

Under outputs/task2/enrichment/execution:
- before/ and after/: runnable-query results in CSV and complete JSON.
- comparison.json and comparison.md: final comparison and validation.
- import_report.json: 7 nodes and 8 relationships created.
- repeat_import_report.json: zero nodes and relationships created.
- structured_before_check.json and structured_after_check.json: full content comparisons.
- graph_export/: 7 Work node records, 8 BASED_ON records and extension audit.
- q4_evidence_trace.json: source-level traces for new mixed-source answers.

The prepared directory contains checked evidence, documents, Work registry records, existing movie identities, all candidate decisions and SHA-256 manifest. Original extraction archives are preserved separately.

To rebuild from saved artifacts without new model calls, first reconstruct Task 1 in an empty database using scripts/import_structured.py and outputs/task1, then run:
~~~powershell
python scripts/run_graph_comparison.py --database neo4j
~~~
Use the correct database/URI for the chosen separate reconstruction instance and keep output directories separate from the observed original run. The local-only executable restricts connections to loopback Bolt port 7687. Use --output-dir for a new genuine before/after run.

For an already enriched graph, the command reuses its genuine saved before-state when run with the same output directory and remains idempotent. The standalone scripts/import_text_facts.py --apply imports the checked supplement without relabeling the current graph as a before-state.

## Relation to independent evaluation

The 30-passage human-checked evaluation and frozen predictions are unchanged. Its grounded-relation F1 remains zero for both methods. Successful graph admission of selected development facts is not held-out accuracy and does not improve those scores retroactively. See docs/completed_evaluation_and_error_analysis.md.

Teacher scope confirmation and final repository/defense requirements remain outstanding.

## Local execution restriction

An initial execution was stopped by automatic approval review because of an unexpected external telemetry connection and the risk of unauthorized metadata transmission. Execution resumed only after client telemetry was disabled and a Python audit hook was installed to allow loopback Neo4j port 7687 and reject external DNS/socket connections. No external destination was approved or rerouted. This policy applies to the Python task, not independently running Desktop/server processes.

