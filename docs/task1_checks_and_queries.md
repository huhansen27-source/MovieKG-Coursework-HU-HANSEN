# Task 1 Checks, Human Review and Queries

Current status: 24 October 2026.

## Actual checks

The baseline has 123,293 Movie, 745,175 Person and 1,538,570 directed PARTICIPATED_IN relationships. Exact empty-database reconstruction and zero-growth reimport were recorded. Full source-versus-graph record checks and independent Q1-Q3 CSV joins are saved under outputs/task1.

The strict quality audit remains FAIL because one title, one name and source records with absent endpoints are disclosed. It does not indicate unexplained import loss. See data_access_and_quality.md and outputs/task1/checks/data_quality_findings.md for exclusions and the exact count equation. Do not relabel that archived diagnostic as PASS.

Graph enrichment adds only Work and BASED_ON. Full normalized content hashes before and after enrichment match every original structured record.

## Completed human review

HANSEN HU approved all 30 sampled facts through explicit chat review: 10 movie properties, 10 person properties and 10 participation facts. Source excerpts and previously saved read-only graph audit values were displayed side by side. The human did not directly open the large CSVs or independently query the live database during this review.

This purposive check establishes sampled import agreement with the supplied snapshot, not independent external IMDb accuracy or statistical domain accuracy. Human review fields and actual timestamps are in manual_review_worksheet.csv; decisions and previous versions are retained in review_history. Automated agreement is separately recorded and is not called human annotation.

## Queries

Q1-Q3 have runnable Cypher, saved answers and independent source-join checks. They return 15, 15 and 9 rows respectively. Their content is unchanged after enrichment. IMDb principals are not complete end credits; writer category is broader than screenplay credit.

## Evidence

- outputs/task1/baseline_manifest.json and three baseline CSVs.
- outputs/task1/empty_database_import.json and empty_database_verification.json.
- outputs/task1/reimport_verification.json.
- outputs/task1/checks/graph_check.json and data_quality_findings.md.
- outputs/task1/checks/manual_review_worksheet.csv, manual_review_metadata.json and review_history/.
- outputs/task1/questions/: original Q1-Q3 results and source joins.
- outputs/task2/enrichment/execution/structured_before_check.json and structured_after_check.json: full structured preservation.
- outputs/task2/enrichment/execution/before and after: all five questions.

## Reproduce safely

Use the clean-rebuild workflow in clean_rebuild.md for a new full verification. Preserve original baseline evidence and choose new report/output paths for fresh checks.

check_graph.py is a read-only strict quality diagnostic for the structured data; its expected source-quality findings are retained. Existing archived runners may have older connection defaults. The current clean-rebuild and enrichment entry points disable client telemetry and enforce loopback-only graph execution. No credentials belong in submitted files.
