# Evidence-Backed Graph Enrichment and Five-Question Comparison

Current execution status: COMPLETE on the original neo4j database. Seven Work nodes and eight BASED_ON edges were imported, checked and queried. See graph_enrichment_results.md and execution/comparison.json under outputs/task2/enrichment.

## Prepared facts

outputs/task2/enrichment/prepared contains 8 automatically accepted development facts resolving to 7 distinct novels and 8 existing films. Archive replay, input hashes, exact evidence spans, scoped source identifiers, author/type context and Task 1 movie identities were validated. Evidence is assistant-inspected and automatically guarded, not represented as human-approved development gold.

- Dune: Part One -> Dune, Frank Herbert.
- Dune: Part Two -> the SAME Dune Work ID.
- The White Tiger -> The White Tiger, Aravind Adiga.
- Enola Holmes -> The Case of the Missing Marquess, Nancy Springer (specific novel, not the series).
- The Pale Blue Eye -> The Pale Blue Eye, Louis Bayard.
- Rebecca -> Rebecca, Daphne du Maurier.
- News of the World -> News of the World, Paulette Jiles.
- Where the Crawdads Sing -> Where the Crawdads Sing, Delia Owens.

Rebecca and News of the World have overlong raw Work-mention boundaries. Their archived full passages explicitly support the identified novel adaptations. The original extraction records remain unchanged; boundary caveats are recorded in manifest.json. This graph admission does not revise the held-out evaluation.

The other 8 candidates in the same development run remain unresolved and are not imported. Rejected and unresolved evaluation candidates also remain unchanged and are not imported.

## Execute after starting the existing database

Start the existing DBMS instance in Neo4j Desktop and wait for Running. Use the original neo4j database containing the preserved Task 1 graph. Do not create a replacement empty database.

From the MovieKG-Coursework project root:

~~~powershell
python scripts/run_graph_comparison.py --database neo4j
~~~

Enter the existing database password at the prompt, or set NEO4J_PASSWORD in the current shell. Credentials are not stored in project scripts.

For preparation only, without any graph write:

~~~powershell
python scripts/import_text_facts.py
~~~

The combined command:
1. Replays archived extraction and verifies the prepared evidence bundle.
2. Verifies every original structured record against the immutable Task 1 CSV exports.
3. Executes all five runnable Cypher queries on the original unexpanded graph and saves even empty CSVs with headers.
4. Creates the Work unique-ID constraint and atomically imports validated Work nodes and Movie-to-Work BASED_ON edges. It does not create, update or delete Movie, Person or participation data.
5. Validates directions, endpoint identities, required properties, pair uniqueness, assertions and evidence references; exports Work and BASED_ON data.
6. Reimports the same facts and requires zero created nodes and relationships.
7. Executes the same five queries again and independently validates Q4 against the original director CSV join and Q5 against shared-work evidence plus the original staff CSV join.
8. Rechecks every original structured record and saves comparison results.

If interrupted after import, rerun using the same output directory: the genuine saved unexpanded results are reused, and the importer is idempotent. A populated enrichment graph without a genuine saved before-state is rejected rather than mislabeled as a baseline.

## Saved executed outputs

outputs/task2/enrichment/execution:
- execution_status.json: actual status, error or completed report.
- before/ and after/: Q1-Q5 CSVs and complete JSON results.
- import_report.json and repeat_import_report.json.
- structured_before_check.json and structured_after_check.json.
- graph_export/work_nodes.json, based_on_edges.json and graph_check.json.
- q4_evidence_trace.json: new query answers mapped back to versioned source text and extraction run.
- comparison.json and comparison.md.

The baseline exports remain at outputs/task1. The enriched graph is reconstructed by importing that baseline first and then running this evidence-backed importer; no new LLM or extraction API calls are needed.

## Interpretation

Q1-Q3 should retain their structured answers; Q4/Q5 gain answers from selected development evidence. Actual saved before/after rows are 15/15, 15/15, 9/9, 0/2 and 0/1 for Q1-Q5. An empty pre-enrichment Q4/Q5 means the baseline lacks the required facts, not that there are no real adaptations.

Source coverage is limited: IMDb principal credits are not complete end credits, and absent adaptation edges are not negative adaptation facts. Task 1's known source-quality omissions remain disclosed. The frozen independent evaluation still reports its actual zero grounded-relation F1; development graph admission is a separate application step and does not change that result.

## Resolved startup history

On 24 October 2026 the local Bolt connection was refused because Neo4j was stopped. A startup attempt using the installed Neo4j launcher failed because this session could not write the DBMS log files under the user's Neo4jDesktop2 directory. No configuration was changed or permission bypass attempted. The user subsequently started the instance through Desktop, and the guarded combined command completed successfully.



## Local execution privacy

An initial execution was stopped by automatic approval review because an unexpected external telemetry connection was not authorized. The client now uses telemetry_disabled=True and local_graph_network.py rejects external DNS and socket connections, allowing only loopback Neo4j port 7687. Policy verification tested the audit hook without making network connections. This restriction applies to the Python coursework task; independently running Neo4j Desktop/server processes remain outside its control. No external destination was approved or rerouted. See outputs/task2/enrichment/local_network_policy.json.
