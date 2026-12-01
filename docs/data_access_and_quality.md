# Data Access, Provenance and Missing-Value Policy

## Exact coursework snapshot

The original filtered project CSVs are movies_nodes.csv, persons_nodes.csv and movie_person_edges.csv. The pinned graph-rebuild snapshot is outputs/task1/movies_nodes.csv, persons_nodes.csv and movie_person_edges.csv, with hashes/counts in baseline_manifest.json. These files have different roles: the original edge file contains duplicates and invalid endpoint references; the graph export contains the actual importable baseline.

Original filtering uses movie titles dated 2020 onward and selected IMDb principal credits. Full upstream IMDb download dates were not recorded. Do not invent a retrieval date or claim that today's upstream files reproduce the same snapshot. IMDb source/access information is https://data.imdb.com/non-commercial-datasets/. Follow the applicable terms before redistributing files; when data cannot be included, give authorized access instructions and record the exact snapshot/hash used.

The v2 graph rebuild requires the three validated baseline CSVs. The independent source joins require the original filtered CSVs. The fresh evaluation scorer verifies the pinned baseline movie CSV in addition to the included frozen evaluation files. A fresh upstream download alone is insufficient for identical counts. The original repository source is https://github.com/huhansen27-source/Movie-Knowledge-Graph-Construction-Guide; publication of this coursework version is a separate task and is not claimed by that link.

## Text data

Saved Wikipedia body text, revision URLs, retrieval timestamps, local text hashes and attribution are under data/raw and data/raw/expanded. Keep the CC BY-SA 4.0 notices in both ATTRIBUTION.md files and source records. Pilot excerpts are short development fragments, not full evaluation paragraphs. The two held-out sets contain 30 complete paragraphs each. The 10 fresh held-out films and their passages are distinct from the 10 historical evaluation films and the 30 development films. See [fresh evaluation](fresh_evaluation_10.md) and [the historical evaluation](independent_evaluation.md).

## Structured missing-value and exclusion policy

- Preserve unknown optional birth years as null.
- Preserve the existing missing title for Movie tt37879948 and missing name for Person nm16712594 as null. Flag them; do not infer replacements. Stable IDs remain usable, but required-display-field quality checks remain FAIL.
- Deduplicate only identical person/movie/role keys. Different roles on the same person/movie pair are valid.
- Source edges with absent node records are excluded from the valid graph baseline and retained in an explicit exception CSV. They are not dangling relationships in Neo4j.
- The strict original-source importer rejects invalid endpoint batches rather than silently discarding them. Exact reconstruction uses the validated baseline export. If original sources are cleaned later, save a new version and its exclusions; do not overwrite the immutable baseline.
- Correct facts only with attributable source evidence and a new recorded version. Snapshot agreement is not independent external factual accuracy.

The relationship reconciliation is:
1,554,278 raw rows - 15,443 repeated-key rows - 265 distinct absent-endpoint keys = 1,538,570 graph edges.
The 265 invalid keys occur in 266 raw rows. Sets, not only this arithmetic, were checked. See outputs/task1/checks/data_quality_findings.md and source_edges_missing_endpoints.csv.

## Text matching and graph admission

Only explicit source-supported novel adaptations with resolved movie/work identities are admitted. Uncertain, unsupported, negated, proposed-only or out-of-model cases remain unresolved/rejected and are retained. Sequel/remake/shared-franchise facts do not create BASED_ON by themselves.

The October checkpoint had seven Works and eight edges. The 29 November v2 reconstruction records 24 Works, 25 accepted edges and one withdrawn record. The current supplement retains reviewed development evidence. Evaluation references and immutable predictions are stored separately.

## Provenance lookup

Structured facts use their source CSV, stable IDs, property/role key and recorded source-row references for manual samples; full source joins and normalized hashes verify content. Text assertions use movie/work IDs, assertion/evidence ID, run ID, document hash, exact span and revision URL. Q4 examples resolve through outputs/task2/enrichment/execution/q4_evidence_trace.json.

The graph can be reconstructed from the Task 1 baseline and the reviewed Work/BASED_ON supplement without making new model calls. Request authorized access to the exact CSVs from HU HANSEN, then validate the filenames and SHA-256 values against [snapshot_manifest.json](../snapshot_manifest.json). The archived query results and audit reports are available directly in the package.
