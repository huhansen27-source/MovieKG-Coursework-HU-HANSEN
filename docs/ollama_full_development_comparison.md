# Full local Qwen development comparison

HU HANSEN | 7 November 2026

Qwen processed the 30-film development batch (96 documents), using 26 new responses and 4 matching archived responses. 30 raw responses were retained. Request outcomes: {'screened': 20, 'screened_with_record_errors': 10}.

| Diagnostic | Count |
| --- | ---: |
| Context-rule candidates | 48 |
| Context-rule automatic accepts | 33 |
| Raw model relations in structurally readable responses | 45 |
| Raw model labels of supported in those responses | 41 |
| Invalid entity records | 14 |
| Invalid relation records | 5 |
| Screening: attribution_needs_review | 3 |
| Screening: identity_needs_review | 12 |
| Screening: invalid_record | 5 |
| Screening: model_uncertain | 3 |
| Screening: rule_aligned_candidate | 15 |
| Screening: source_guarded | 7 |

Quote validation operates per record. An ambiguous or changed quote is not repaired; unrelated valid records remain available. A locally aligned candidate requires agreement with a contextual-rule record at the same evidence span, including novel type, title and author. It is a hybrid screening outcome, not independent model correctness or human approval.

The remake-chain and early-project guards act on the attributed evidence, not the film ID alone. A guarded passage does not invalidate other direct evidence about the same movie and work.

The raw model labels and the screening outcomes are retained separately. A failed request or invalid document envelope is not a no-relation prediction. Counts are descriptive because the development corpus has no exhaustive reference labels and the screening uses the contextual rules. No precision, recall, F1, independent evaluation or graph import is claimed.

Original evaluation locks and historical prediction hashes were verified. No new evaluation prose was used.

Artifacts: `outputs/task2/expansion50/llm_development/ollama_runs/20261107T071156610620Z/`. See `per_film_comparison.csv`, `relation_review.csv`, `development_comparison.json` and the per-film raw and screened files.
