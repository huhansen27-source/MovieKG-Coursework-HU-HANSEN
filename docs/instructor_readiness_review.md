# Current Instructor-Style Readiness Review

Historical review, 24 October 2026. See the [current submission checklist](../SUBMISSION_CHECKLIST.md) for the revised scope and current evidence. Basis: the supplied assignment and saved execution evidence. This is a readiness assessment, not teacher approval or a grade.

## Completed evidence

- Proposal: dated four-page plan, schema diagram, five questions, five source-fact mappings, sources, evaluation plan and fallback.
- Task 1: stable IMDb IDs; reproducible batched import; preserved baseline; empty rebuild and repeat-import evidence; full checks and source-count reconciliation; 30 human-reviewed sampled facts; Q1-Q3 and independent source joins.
- Task 2: saved text/revisions and split; archived rules, extraction and matching; accepted/rejected/unresolved outputs; 30 human-checked final paragraphs; entity/relation/matching metrics; actual baseline comparison and error analysis.
- Connected expansion: 7 Work nodes and 8 BASED_ON edges on the original graph; every original structured record preserved; zero-growth reimport; all five queries before/after with mixed-source source traces.
- Rebuild verification: see clean_rebuild.md for the current independent full-chain run and its actual status.

## Remaining acceptance issues

Teacher agreement on corpus volume, schema, sample and materials has not been established. The local coursework version must be reviewed and submitted to the required public repository; current local files alone do not establish public submission. Individual defense remains unassessed.

The strict Task 1 quality diagnostic retains known missing source values and absent-endpoint source rows. The documented null/exclusion policy is transparent; no values are fabricated. A diagnostic FAIL must not be rewritten to hide it.

The annotation references are AI-assisted and human checked, with explicit user decisions; no independent double-annotation agreement is claimed. Some reference film identities remain unresolved and scoring exclusions are visible. Small-sample, one-publisher coverage and zero grounded-relation F1 must be explained at the defense. The assignment has no fixed accuracy threshold.

## Defense demonstration

Trace a structured fact to its CSV and a BASED_ON fact to its saved passage and run. Explain why both Dune films share one Work, why film and novel same-title records remain separate, and why an ambiguous remake candidate remains unresolved. Run or explain Q4 and Q5, calculate one TP/FP/FN example, discuss a representative error and show reconstruction without new model calls.

Each assignment stage is graded all-or-nothing, with late passing scores halved. No numerical grade is inferred from code completion. Submission index maps current evidence.
