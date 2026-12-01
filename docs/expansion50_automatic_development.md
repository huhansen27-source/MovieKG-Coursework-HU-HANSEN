# Expanded automatic development extraction

Student: HU HANSEN. This is a development experiment, separate from the graph import and independent held-out evaluation.

Subsequent human review: all 28 improved-method unresolved records were audited (24 Accept, 1 Reject, 3 Unresolved). [The human-review report](expansion50_human_review_results.md) records their separate curation and graph integration. Original automatic decisions and the counts below are preserved; human corrections are not substituted into machine predictions or reported as automatic accuracy.

## Corpus

All 30 development films now have three complete saved body paragraphs (90 total). Six historical or supplementary excerpt documents are retained, giving 96 input documents. The missing 35 paragraphs were collected from the original films' pinned Wikipedia revisions. Original text files and frozen evaluation artifacts were not edited. The 20 evaluation films remain excluded from these runs; no new evaluation prose was accessed.

The combined 24-novel gazetteer uses development literary identities. Both variants use exactly the same documents, registry and Task 1 movie snapshot; only the cue vocabulary differs. The extractor remains version 1.0.2. This is a separate expanded-gazetteer development experiment, not a rerun of the old evaluation with an altered registry.

## Results

| Variant | Documents | Raw candidates | Accepted automatically | Rejected | Unresolved | Distinct accepted pairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 96 | 25 | 7 | 0 | 18 | 7 |
| improved | 96 | 47 | 18 | 1 | 28 | 12 |

Accepted means automatic guards passed; it does not mean a human approved the exact predicted spans or assertion in that document. Raw predictions are preserved. Both runs replay exactly, including evidence offsets, identities and accepted/rejected/unresolved partitions. No automatic output was imported into Neo4j.

Positive seed pair overlap (out of the 13 previously approved new-film graph facts): baseline=4; improved=4. This is a diagnostic pair overlap, not recall or F1; the seed list is not exhaustive gold and does not validate every supporting prediction.

## Review files

- `outputs/task2/expansion50/automatic_development_complete/manual_document_review.csv`: one row per document (96 rows), both methods' suggestions and blank complete-document review fields. This is an assisted development audit, not blind held-out gold.
- `outputs/task2/expansion50/automatic_development_complete/manual_candidate_review.csv`: all predictions with full document context, automatic decisions and blank human review fields.
- `outputs/task2/expansion50/automatic_development_complete/manual_no_candidate_review.csv`: no-candidate documents, retained so missed facts can be checked.
- `outputs/task2/expansion50/automatic_development_complete/per_film_counts.csv`: film-level detector counts.
- Run folders preserve exact code, rules, inputs, untouched candidates and all decision files. `verified_comparison.json` records replay validation and limits.

## Limits and remaining work

The 15 newly added development films retain previously reviewed paragraph selections with no retained body links; the 15 original development films use structural completion with links. Cohort sampling and link availability differ; development counts are not independent accuracy estimates.

The reviewed workbook does not retain HTML links, so those passages receive no reconstructed links. This can leave same-name novel references unresolved. Rules may miss based upon, split initials into sentence fragments, or mistake early development projects for finished films. Unresolved records remain in the archive rather than being silently corrected.

The old runner's generic pilot-snippets label is inherited boilerplate. The actual run scope is the 90 complete development paragraphs plus 6 retained excerpts described here.

Exhaustive human development review, a justified new method and any planned LLM comparison remain to be completed. Freeze the final method/registry/settings before collecting and annotating the 10 newly reserved evaluation films. Report new evaluation separately from the previously seen original evaluation set. No independent precision/recall/F1 or LLM experiment is claimed by this step.
