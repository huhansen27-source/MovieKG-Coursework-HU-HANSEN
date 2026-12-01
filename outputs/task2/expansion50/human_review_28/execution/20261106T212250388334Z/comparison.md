# Human-reviewed development evidence integration

Student: HU HANSEN. Review date: 7 November 2026. Source: manual_unresolved_improved_28_reviewed.csv.

## Audit decisions

The 28 previously unresolved predictions received 24 Accept, 1 Reject and 3 Unresolved decisions. Reviewers and dates are retained. All human support quotations match saved source text or explicit same-article context. Original raw predictions, automatic decisions and held-out gold were not changed.

The 24 accepted evidence records resolve to 17 unique film/novel pairs. Thirteen of these pairs were already in the graph. Four new pairs were added:

- All Quiet on the Western Front -> All Quiet on the Western Front (Erich Maria Remarque).
- Knock at the Cabin -> The Cabin at the End of the World (Paul G. Tremblay).
- Emma. -> Emma (Jane Austen).
- The Wonder -> The Wonder (Emma Donoghue).

## Graph counts

| Element | Before | After |
| --- | ---: | ---: |
| Movie | 123,293 | 123,293 |
| Person | 745,175 | 745,175 |
| PARTICIPATED_IN | 1,538,570 | 1,538,570 |
| Work | 19 | 23 |
| BASED_ON | 21 | 25 |

The first application added 4 Work nodes, 4 BASED_ON relationships and 24 human evidence records. Existing Work identities and all previous relation metadata/evidence were preserved. A repeat application added zero nodes, zero relationships and zero evidence records.

## Unresolved and out-of-scope records

The three Unresolved records retain their human work title, author, type and year in the audit layer. They never create a relationship or a new standalone Work node. They are:

- improved_012: A Man Called Otto; work candidate A Man Called Ove; relation_supported=uncertain.
- improved_017: Pinocchio; work candidate The Adventures of Pinocchio; relation_supported=uncertain.
- improved_025: The Amateur; work candidate The Amateur; relation_supported=uncertain.

The Last Duel record is rejected from the novel-only model because its literary source is nonfiction. Its relation_supported=yes and identified work remain in the audit: rejection from scope is not a claim that the real-world adaptation is false.

The Pinocchio remake-chain record remains Unresolved. Its separately approved Literary Hub direct evidence remains valid, so the existing graph relation is retained. The same distinction applies to The Amateur: the uncertain 2006 project does not invalidate direct evidence about the 2025 film.

Title and author variants were reconciled explicitly: The Tearsmith uses the existing Fabbricante di lacrime alias; Frankenstein; or, The Modern Prometheus reuses the existing Frankenstein identity; Paul Tremblay uses the existing Paul G. Tremblay work identity. Human wording and missing year fields are preserved separately from canonical registry properties.

## Query comparison

| Query | Before rows | After rows |
| --- | ---: | ---: |
| Q4_all_corpus_directors | 23 | 27 |
| Q5_all_corpus_shared_works | 2 | 2 |

The original fixed Q1-Q5 answers remain unchanged. The wider Q4 joins IMDb director credits with reviewed literary-adaptation facts; the wider Q5 retains both principal-credit lists for each shared-novel pair. Independent CSV joins validate both result sets.

## Reproducibility and limits

Both complete-development automatic runs replay exactly. The original frozen methods, data locks and 28 locked prediction artifacts pass hash checks. No new evaluation prose was accessed for this audit.

The normalized reviewed CSV and archived Library parsed read are in data/annotations/expansion50/. The normalized CSV is a derivative, not a byte-for-byte claim about the upload. Accepted, rejected and unresolved audit records, input hashes, before/after snapshots and query CSVs are archived under `outputs/task2/expansion50/human_review_28/execution/20261106T212250388334Z/`.

Current graph-import success does not establish automatic extractor precision/recall/F1. This is an assisted development audit of only 28 unresolved predictions. Unreviewed automatic accepts, rejected candidates and no-candidate documents are not exhaustive reference annotation. A justified new method/LLM comparison, method freeze before new evaluation collection, independent evaluation and an empty-database rebuild of the extension remain outstanding.
