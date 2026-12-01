# Signed development import: completed and verified

HU HANSEN | 7 November 2026

The signed audit contains 45 records: 25 authorized primary rows, 16 merged records, 3 held records and 1 rejected record. The import list and audit agree on the primary row IDs, work fields, evidence quotes, reviewer and sign-off. Only the signed primary import list supplies evidence for this operation.

Twenty-four rows fit the existing novel-only graph, including the reviewed children's novel. The signed row `rel_020` for *The Green Knight* is separately recorded as a scope exclusion because its work is a poem. Its approval remains preserved in the signed source. The importer does not extend the schema or silently convert the poem to a novel.

Five full-sentence quotes identify shorter excerpt documents in the signed table. Each quote was located verbatim and uniquely in a saved complete paragraph for the same movie and Wikipedia revision. Both the signed and validated document IDs are preserved. All 24 eligible pairs match persistent Work identities and already appear in the preceding graph snapshot. The operation therefore requires exactly one existing edge per eligible pair and appends evidence without creating or deleting graph nodes or relationships.

Validation artifacts: `outputs/task2/expansion50/human_signoff_45/`. The earlier frozen evaluation inputs and prediction hashes passed checks. The original signed upload, prior human decisions and raw model responses were not edited.

## Run against the original local MovieKG database

The original MovieKG instance was started in Neo4j Desktop, and all 24 eligible pairs were verified live before import. The import appended 24 signed evidence records to the existing edges. It created zero nodes and zero relationships. The graph still has 123,293 Movie nodes, 745,175 Person nodes, 1,538,570 PARTICIPATED_IN relationships, 23 Work nodes and 25 BASED_ON relationships. Work properties, existing relation metadata and earlier evidence were preserved. Repeating the import added zero evidence records.

Run: `outputs/task2/expansion50/human_signoff_45/execution/20261107T084101210180Z/`. The import receipt, before/after snapshots and verification report are retained there. This is development curation; it does not change independent evaluation results.

To reproduce against the original MovieKG instance:

```powershell
python scripts/import_human_signoff_45.py --apply
```

The command checks the live existing pairs before appending signed evidence, records before/after snapshots, and reruns the same operation to verify that it adds no duplicates. Successful executions are identified by `outputs/task2/expansion50/human_signoff_45/latest_execution.json`.
