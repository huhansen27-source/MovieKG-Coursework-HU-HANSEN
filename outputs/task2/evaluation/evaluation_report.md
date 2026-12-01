# Independent Evaluation Status

Status: computed_pending_instructor_scope_confirmation
Human-approved passages: 30 / 30.
Instructor confirmation: pending.

Both methods use the same locked evaluation texts, movie snapshot, development-only registry and fixed scoring policy. Raw machine outputs are frozen before human correction.

| Method | Entity P | Entity R | Entity F1 | Grounded relation P | Grounded relation R | Grounded relation F1 | Text relation F1 | Correct matches | Unresolved predicted mentions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.7619 | 0.1569 | 0.2602 | 0.0000 | 0.0000 | 0.0000 | 0.4545 | 8 | 13 |
| improved | 0.6296 | 0.1667 | 0.2636 | 0.0000 | 0.0000 | 0.0000 | 0.4348 | 8 | 19 |

See JSON for TP/FP/FN, per-type scores, matching denominators, excluded uncertain reference identities and relation identity-coverage limitations. Human gold and per-mention matching decisions are versioned under scoring_runs/.

This purposive 25-film sample and 30-passage held-out subset are proposed coursework sizes; scope approval must be recorded from actual instructor feedback. No claim of broad film-domain generalization is made.
