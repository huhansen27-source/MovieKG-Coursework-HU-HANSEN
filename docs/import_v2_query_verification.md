# Task 2: v2 import and query verification

HU HANSEN | 9 November 2026

## Current reviewed results

The subsequent corpus review withdrew the evidence `dev50_c001_lithub_e01`
for the live-action *Pinocchio* (`tt4593060`) because its quotation could not
be located in the cited source. The graph preserves that assertion and its
original provenance for audit with `status='withdrawn'`. Queries require
`status='accepted'`; there are 25 accepted and one withdrawn BASED_ON
relationship, and 24 Work nodes.

The live Q4 export now has **27 rows for 25 films**, including both directors
of Guillermo del Toro's *Pinocchio*, whose loose adaptation is still accepted.
The live Q5 export has **one pair**, the two *Dune* films and their principal
credits. Both exports were checked in full against the reviewed CSVs. Author
status was filled on 23 Work nodes; the one anonymous poem retains its existing
status. The correction does not establish that the live-action film was never
adapted from the novel; it records the decision on the project's evidence.

- [Current Q4 CSV](../outputs/task2/expansion50/import_contract_v2/reconciliation/20261109T202715Z/corpus_q4.csv)
- [Current Q5 CSV](../outputs/task2/expansion50/import_contract_v2/reconciliation/20261109T202715Z/corpus_q5.csv)
- [Current verification](../outputs/task2/expansion50/import_contract_v2/reconciliation/20261109T202715Z/verification.json)

## Historical v2 import, before the evidence withdrawal

The local Neo4j development graph was backed up before applying the verified
25-row input. All 25 IMDb IDs matched exactly one Movie node. The importer
matched 24 existing Movie–Work edges and created one edge and one Work for
*The Green Knight*. One previously supported edge was outside the v2 input and
was retained at that stage. The post-import counts were 24 Work nodes and 26 BASED_ON relationships.
A repeat MERGE made no changes.

| Question | Immediately before v2 | After v2 | Answer |
| --- | ---: | ---: | --- |
| Formal Q4: Denis Villeneuve | 2 | 2 | Both *Dune* films adapt Frank Herbert's *Dune*. |
| Formal Q5: shared *Dune* adaptation | 1 | 1 | One film pair, with both sets of principal credits. |
| Supplementary Q4: 50-film corpus | 27 | 28 | Adds David Lowery → *The Green Knight* (2021) → *Sir Gawain and the Green Knight*. |
| Supplementary Q5: 50-film corpus | 2 | 2 | The two *Dune* films and the two *Pinocchio* films; both pairs retain their principal credits. |

The supplementary queries accept novels and poems. The poem has only one
supported film in this corpus, so it creates no shared-work pair. Guillermo
del Toro's *Pinocchio* has the qualifier `loose_adaptation_of` in the query
output. These are counts of director–movie–work paths and unordered film pairs,
respectively, within the 2020–2025 scope. The immediately preceding corpus counts
were reconstructed from the pre-import graph snapshot and the structured credit
CSV. Live answers were checked against the post-import snapshot and source
credits, including the principal staff on both sides of every Q5 pair. The fixed
queries match their original saved answers.

- [Import verification](../outputs/task2/expansion50/import_contract_v2/20261109T200247Z/verification.json)
- [Query comparison and four CSV exports](../outputs/task2/expansion50/import_contract_v2/query_checks/20261109T200631Z/)
- [Supplementary Q4](../queries/q4_corpus_literary_works.cypher)
- [Supplementary Q5](../queries/q5_corpus_shared_literary_works.cypher)

The development poem and adaptation qualifier do not change the frozen
novel-only evaluation protocol. See [fresh evaluation results](fresh_evaluation_10.md)
for the separately scored 30-passage benchmark.
