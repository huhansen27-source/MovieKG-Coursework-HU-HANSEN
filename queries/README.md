# Formal Project Queries

For the 9 November development graph, use `q4_corpus_literary_works.cypher`
and `q5_corpus_shared_literary_works.cypher` to include both novels and poems.
They take the same 50-film `movie_ids` parameter and only count accepted
evidence. The latest verified exports have 27 Q4 rows and one Q5 pair. See
[the review and verification](../docs/import_v2_query_verification.md).

The 6 November 2026 expansion preserves these five fixed queries. It adds `q4_corpus_literary_adaptations.cypher` (all corpus directors) and `q5_corpus_shared_novels.cypher` (all shared corpus novels), both parameterized by `movie_ids` from `data/processed/corpus_manifest_50.csv`. The completed integration produced Q4 paths 8 to 23 and Q5 pairs 1 to 2. See `docs/expansion50_integration_results.md` and `outputs/task2/expansion50/latest_execution.json`; this run is separate from the historical enrichment below.

All five questions have been executed before and after enrichment on the original neo4j graph. Saved CSV/JSON results are in outputs/task2/enrichment/execution/before and after.

| Question | Runnable file | Before rows | After rows |
| --- | --- | ---: | ---: |
| Q1 | q1_dune_cast_and_crew.cypher | 15 | 15 |
| Q2 | q2_dune_shared_people.cypher | 15 | 15 |
| Q3 | q3_javier_bardem_directors.cypher | 9 | 9 |
| Q4 | q4_villeneuve_literary_adaptations.cypher | 0 | 2 |
| Q5 | q5_dune_shared_novel.cypher | 0 | 1 |

The .planned.cypher files are historical design artifacts. Use the runnable files above.
The historical `scripts/run_graph_comparison.py` workflow assumes a separate Task 1-only database (or its archived original before-state) and validates exactly the original eight-fact supplement. Do not use it to validate the newly expanded live graph. `scripts/integrate_expansion50.py` handles the reviewed development-fact expansion. Read docs/graph_enrichment_results.md for original identity/evidence checks, preserved baseline, results and limits.
