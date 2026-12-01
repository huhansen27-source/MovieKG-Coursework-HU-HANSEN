# Task 2 Extraction Outputs

Read docs/text_extraction_and_matching.md for commands, matching policy and limitations.

- latest_run.json: current run IDs and baseline/improved development comparison.
- comparisons/: versioned JSON and English Markdown comparisons.
- runs/: archived inputs, raw candidates, evidence, rules, code and run metadata.
- raw_candidates.jsonl: untouched detector output for the latest selected variant.
- accepted_results.csv: automatically accepted records for that variant.
- rejected_candidates.csv: rejected records for that variant; headers retained when empty.
- extraction_results.csv: convenient latest result table (improved when both variants run).
- evidence.jsonl: corresponding detailed evidence records.
- unresolved_matches.csv: unresolved candidates in the latest comparison; header-only when none.
- run_validation.json: latest archived-output hash/span and offline replay validation.
- regression_tests.json: synthetic software test result; not extraction accuracy.

accepted denotes automatic rule/identity checks, not human approval. No graph enrichment has been imported. These five source documents are short development snippets; do not present their counts as held-out evaluation metrics. Work identities are explicitly curated in data/processed/work_registry.jsonl, and original source attribution remains in data/raw/ATTRIBUTION.md.
