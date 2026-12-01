# Enrichment and Query Review Bundle

Actual original-database execution is complete. Start with docs/graph_enrichment_results.md.

This is a supplement for the existing MovieKG-Coursework project, not a replacement for the full structured dataset. It contains the exact prepared development facts, archived extraction run, importer and local-network guard, runnable queries, before/after outputs, extension graph export and checks. The full Task 1 CSVs are intentionally omitted. Retain outputs/task1 baseline CSVs and use their acquisition/reconstruction instructions.

To reconstruct a new graph, import the Task 1 baseline first, then run scripts/run_graph_comparison.py using a separate --output-dir. For the original already enriched database, the same execution output directory preserves the genuine recorded before-state. No new model or extraction API calls are required. Connection is restricted to local Bolt port 7687; client telemetry is disabled.

The held-out accuracy results remain unchanged and are included only as context. These imported development facts are not a replacement evaluation. Teacher scope confirmation and final public submission remain separate.
