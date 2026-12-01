# Movie Knowledge Graph Project Proposal

HU HANSEN  |  23 October 2026

I propose to extend an existing IMDb movie graph with source-supported links to literary novels. The project will let film enthusiasts trace collaborations and compare adaptations while checking the evidence behind each new fact. The structured baseline has been rebuilt successfully; automated text extraction and its evaluation are planned work.

## 1 Users Problem and Scope

The intended users are film enthusiasts and students exploring who worked together and which films adapt the same book. Separate tables make these connections difficult to follow. A graph connects films through people and novels, supporting the five questions on page 2. Answers describe the selected data, not a complete filmography or all end credits.

The retained baseline includes movie records dated 2020 onward. Q3-Q5 are restricted to dataset years 2020-2025. Task 2 adds novels and explicit adaptation facts only. Sequels, remakes, shared franchises, filming locations, recommendation models and a chatbot are outside this proposal. A sequel can share a novel only when its own source text supports that adaptation.

## 2 Data Sources and Current Preparation

Structured inputs are IMDb title.basics, title.principals and name.basics TSV files [2]. The current CSV snapshot produces 123,293 Movie nodes, 745,175 Person nodes and 1,538,570 PARTICIPATED_IN relationships. Export hashes, zero-growth reimport checks and an independent empty-database rebuild are saved in outputs/task1. The original TSV download date was not recorded; any reacquisition will record its date and hashes.

| Pilot movie | Year | IMDb ID | Text source |
| --- | --- | --- | --- |
| Dune: Part One | 2021 | tt1160419 | [3] |
| Dune: Part Two | 2024 | tt15239678 | [4] |
| The White Tiger | 2021 | tt6571548 | [5] |
| Enola Holmes | 2020 | tt7846844 | [6] |
| The Pale Blue Eye | 2022 | tt14138650 | [7] |

Five English Wikipedia body excerpts have been saved with source revisions and CC BY-SA attribution. Each is only 10-24 words, sometimes assembled from separate source spans with boundaries recorded. They are development examples, not evaluation data. I plan to expand to 20-30 films with complete relevant passages and negative or ambiguous cases, subject to teacher agreement.

Source examples: Movie {tconst: tt1160419, title: Dune: Part One, year: 2021}; participation {nconst: nm0898288, tconst: tt1160419, role: director}. A saved text clause reads "adapted from the 2006 novel by Louis Bayard" [7]; its film identity is supplied by the article context.

<!-- page break -->

## 3 Five Questions and Verification

### Q1 Principal credits

Which actors, directors and writers are recorded for Dune: Part One (2021) in the Task 1 baseline?

Task 1 returns person IDs and the recorded actor, actress, director or writer roles for movie tt1160419. The observed result is 15 person-role rows representing 14 people. I check IDs and categories against the source CSV and will manually inspect selected source facts. The writer category can include an original author, not only a screenwriter.

### Q2 Shared personnel

Which people are recorded as participating in both Dune: Part One (2021) and Dune: Part Two (2024), and what roles do they have in each film?

Task 1 follows two participation edges through one Person. The observed answer is 15 shared IDs, with roles retained separately for each movie. An independent intersection of the source edge lists confirms the result. I will explain differences from full cast lists rather than claim complete coverage.

### Q3 Actor and director collaborations

Which directors worked with Javier Bardem through films dated 2020-2025 in the Task 1 baseline, and which films connect them?

Task 1 follows actor to movie to director using nm0000849. The observed result contains 9 actor-director-film combinations across 8 films and 8 directors. Each row requires an acting credit and a director credit on the same movie. Source CSV joins confirm the pairs and years; co-directors remain separate rows.

### Q4 Literary adaptations by the selected director

Which films dated 2020-2025 and directed by Denis Villeneuve are supported by the selected texts as adaptations of literary novels, and which novels do they adapt?

Task 2 combines IMDb director/year facts with text-derived BASED_ON links. Source-backed positive expectations are the two Dune films and Frank Herbert's Dune [3,4]. Every returned movie-work link must resolve to an exact supporting passage and a documented identity match. This answer is currently unsupported by the baseline, not a negative finding.

### Q5 Films sharing a literary source

Which different films dated 2020-2025 adapt Frank Herbert's novel Dune, and which principal cast and crew are recorded for each film?

Task 2 follows two Movie nodes to the same Work and then retrieves their principal personnel. The expected positive pair is tt1160419 and tt15239678 [3,4]. I will verify each adaptation independently, resolve the shared novel identity and return each unordered film pair once. Shared cast alone is insufficient evidence.

Q2 and Q3 each traverse at least two domain relationships; Q4 and Q5 add further multi-hop, mixed-source answers. Links to documents do not count as domain hops. Q1-Q3 queries and results are saved; Q4-Q5 files are marked planned and have only passed syntax checks.

<!-- page break -->

## 4 Graph Model Identity and Evidence

![Domain schema](images/proposal_schema.png)

Movie uses the existing IMDb tconst and Person uses nconst. Work has an immutable local work_id, title, author and kind, initially novel. For example, work:frank-herbert:dune identifies the literary work rather than an edition, franchise or film. A reviewed registry preserves IDs and aliases. Author remains a property in this minimal model [8].

I will resolve movie mentions with title, year, director and article context, and works with title, author and type. Same spelling does not prove identity. Uncertain candidates remain unresolved. BASED_ON points from Movie to Work and accepts only explicitly supported adaptations. Repeated imports merge the same endpoint pair and retain unique supporting evidence IDs.

Versioned files retain document ID, source URL/revision, exact text, text hash and offsets. Evidence records add the resolved IDs, extraction method, run ID and match decision. Run metadata stores code/settings, prompts or rules, model details when applicable and exact raw outputs before correction. The graph stores assertion_id, accepted status and evidence references; a non-empty ID alone is not proof of support.

## 5 Five Source Facts Mapped to the Model

| Fact | Source-supported statement | Graph mapping |
| --- | --- | --- |
| F1 | IMDb edge CSV: Denis Villeneuve is credited as director on Dune: Part One. | Person nm0898288 -> Movie tt1160419; PARTICIPATED_IN role=director. |
| F2 | IMDb edge CSV: Javier Bardem is credited as actor on Dune: Part One. | Person nm0000849 -> Movie tt1160419; PARTICIPATED_IN role=actor. |
| F3 | The first Dune film adapts Frank Herbert's novel [3]. | Movie tt1160419 -> Work Dune; BASED_ON, with passage evidence. |
| F4 | Dune: Part Two continues adapting that same novel [4]. | Movie tt15239678 -> the SAME Work Dune; separate supporting evidence. |
| F5 | Enola Holmes adapts The Case of the Missing Marquess by Nancy Springer [6]. | Movie tt7846844 -> Work for the specific novel; not the series node. |

F1-F2 already exist and were checked against the source CSV. F3-F5 are inspected source facts illustrating the proposed mapping; no extraction pipeline or BASED_ON import has yet produced them. The novel links in the Dune and Enola articles provide context where a short excerpt does not name the complete work.

<!-- page break -->

## 6 Implementation Plan and Deliverables

| Stage | Discussion and deadline | Work and deliverables |
| --- | --- | --- |
| Proposal | 28 Oct / 3 Nov | Agree questions, schema, corpus size, evaluation sample and submission format. |
| Task 1 | 17 Nov / 1 Dec | Retain the verified baseline; finish manual source checks and provenance; submit rebuild code, checks and Q1-Q3 results. |
| Task 2 | 15 Dec / December credit day | Expand texts; extract and match; validate evidence; evaluate baseline/change; run all five questions and compare before/after. |

For Task 1, I will manually verify a proposed 30 source facts spanning movie properties, person properties and participation roles. For Task 2, I will freeze development rules, match mentions to the registry, retain rejected/unresolved outputs and import only accepted facts into the same graph. The public GitHub submission will include code, access instructions, graph exports, checks, saved answers and reconstruction steps. IMDb access and redistribution will follow its non-commercial terms [2]; access instructions can replace restricted uploads.

## 7 Evaluation Tools and Fallbacks

Proposed evaluation: 30 complete passages from at least 10 previously unused film articles, including positive, negative and ambiguous cases; the teacher must confirm the size and selection. Exclude the five pilot articles and any other development examples. A person will annotate all Movie/Work mentions, BASED_ON relations and identity matches covered by the schema. Authors are matching context, not new Person extractions. Fix span/type and identity rules before testing; do not tune on this sample.

Compare a rule baseline detecting "based on" with one change: add the cues "adapted from", "adapts" and "adaptation of". Keep the same inputs, entity recognizer, matching rules and scoring. Report entity and relation precision, recall and F1 separately, with correct/incorrect/missed counts. Precision measures correct predictions; recall measures recovered reference items. Relations require correct type, direction and grounded endpoints. For matching, report correct matches, all checked mentions, resolved totals and unresolved cases. Save pre-correction outputs, explain errors and report the actual comparison even without improvement.

Tools: Python 3.11.9, Neo4j Enterprise 2026.10.0, driver 6.4.1, pandas and Cypher; FastAPI/ECharts remain optional presentation tools. The initial extractor uses rules. ChatGPT/Codex assists planning, coding and editing; record session dates and prompts, noting that its exact backend version is not exposed. Any later LLM experiment must log the available model ID/version, settings and raw outputs. LLM responses are not factual sources. If a source is unavailable, use a cited licensed alternative; if a model/API is unavailable, keep the rule pipeline. Reduce corpus size only with teacher agreement, preserving evaluation independence.

## References

[1] Course project assignment brief. Supplied handout, 3 pages. Schedule and submission requirements.

[2] IMDb. Non Commercial Datasets. Data fields, access and licensing. [Source](https://data.imdb.com/non-commercial-datasets/)

[3] Wikipedia contributors. Dune 2021 film. Revision 1380568702. [Source](https://en.wikipedia.org/w/index.php?title=Dune_(2021_film)&oldid=1380568702)

[4] Wikipedia contributors. Dune Part Two. Revision 1380719911. [Source](https://en.wikipedia.org/w/index.php?title=Dune:_Part_Two&oldid=1380719911)

[5] Wikipedia contributors. The White Tiger 2021 film. Revision 1379136852. [Source](https://en.wikipedia.org/w/index.php?title=The_White_Tiger_(2021_film)&oldid=1379136852)

[6] Wikipedia contributors. Enola Holmes film. Revision 1381147107. [Source](https://en.wikipedia.org/w/index.php?title=Enola_Holmes_(film)&oldid=1381147107)

[7] Wikipedia contributors. The Pale Blue Eye. Revision 1381311390. [Source](https://en.wikipedia.org/w/index.php?title=The_Pale_Blue_Eye&oldid=1381311390)

[8] Negro A et al. Knowledge Graphs and LLMs in Action. Manning, 2026. Chapters 3 and 5-8.

Web sources inspected 23 October 2026. Wikipedia excerpts retain CC BY-SA 4.0 attribution in data/raw/ATTRIBUTION.md. Evaluation sizes and expanded data volume are proposals for instructor agreement, not completed results.

