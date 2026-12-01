# Movie Knowledge Graph — Defense Notes

HU HANSEN | 9 November 2026

1. **Purpose.** I connect IMDb credits with literary adaptation evidence in
   Neo4j. A Movie keeps its IMDb ID; a Work has its own stable ID.
2. **Task 1.** I imported 123,293 movies, 745,175 people and 1,538,570
   participation relationships. The repeat import did not create duplicates.
   Q1–Q3 cover the first *Dune*, the two films' shared staff, and Javier Bardem's
   directors. The structured checks retain and explain source exceptions.
3. **Task 2.** I added evidence-backed Movie → Work edges. Both *Dune* films
   point to Frank Herbert's novel. The live graph has 24 Works and 25 accepted
   relationships, plus one withdrawn assertion kept for audit. Supplemental
   Q4 has 27 director–movie–work rows; Q5 has one pair, the two *Dune* films,
   with both sets of credits. The two directors of Guillermo del Toro's
   *Pinocchio* remain in Q4; the withdrawn live-action evidence does not count.
4. **Evaluation.** Five frozen methods were tested on 30 held-out passages
   from ten films. The reference labels were AI-drafted and human-approved.
   The contextual rules found five of eleven relations with exact spans and
   no false positives, giving 62.5% text-relation F1. No method resolved both
   endpoint IDs for any predicted relation. Movie IDs were present; Work IDs
   were missing. The next experiment should test a resolver for unseen novels
   on a new holdout, using development data to design it.
5. **Reproduction.** The original 7-Work / 8-edge experiment was fully rebuilt
   in an empty database. The expanded graph was verified live and its latest
   query outputs were compared against the reviewed CSVs. The historical
   empty-database test does not establish an expanded empty-database rebuild.

Open the [submission index](submission_index.md) for the reports and runnable
queries. The [October presentation](presentation/README.md) is a historical
visual aid; use the figures above when discussing the current version.
