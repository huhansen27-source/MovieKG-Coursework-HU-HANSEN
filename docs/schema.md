# Minimal Text-Enrichment Schema

Project: Movie Knowledge Graph Construction and Enrichment from Structured Data and Text

Schema version: `1.0.0` | Defined: 23 October 2026

The schema was first executed on 24 October 2026 with seven Work nodes and eight BASED_ON edges. The [29 November v2 reconstruction](../outputs/full_rebuild_v2/latest_run.json) records 24 Works and 26 BASED_ON edges, including one withdrawn record. Independent evaluation and all five before/after queries are complete. Teacher scope agreement remains separate.

## 1. Scope and design choices

Keep the Task 1 Movie, Person and PARTICIPATED_IN data intact. Add one node label,
`Work`, and one directed domain relationship, `BASED_ON`. This version accepts
literary novels only (`kind='novel'`); adding other literary forms requires an
explicit versioned extension. Q4 and Q5 use movie years 2020-2025, as fixed in
`project_questions.md`; the larger Task 1 graph remains intact.

Work is a node because several films may adapt the same literary work. A title
string on Movie would not establish shared identity. Author is a descriptive Work
property in this minimal version; no author node or WROTE relationship is added.

Evidence remains in versioned local files linked by IDs. This avoids introducing
Document, Passage and ExtractionRun graph nodes before they are needed. Those file
records are required provenance, not extra domain graph relationships.

```mermaid
flowchart TD
    P["Person: IMDb nconst"] -->|PARTICIPATED_IN| M["Movie: IMDb tconst"]
    M -->|BASED_ON| W["Work: stable local work_id"]
```

The diagram shows domain topology. Provenance files are described below and are
not counted as hops in the formal questions.

## 2. Existing graph contract

| Element | Fields | Rules |
| --- | --- | --- |
| Movie | `tconst`, `title`, `year`, `genres` | `tconst` is unique; retain the existing IMDb identity and data |
| Person | `nconst`, `name`, `birthYear` | `nconst` is unique; retain Task 1 records |
| Person -> Movie: PARTICIPATED_IN | `role` | Existing direction and role values are unchanged |

A text mention must resolve to an EXISTING Movie by ID. Use title, year, director
and source context to disambiguate. An uncertain match does not create a new Movie.
Title-only matching is insufficient. The source title 'Dune' may require contextual
resolution to the 2021 movie rather than a novel, series or older film.

## 3. Work node

| Property | Type | Required | Meaning |
| --- | --- | --- | --- |
| `work_id` | String | Yes | Immutable ID from the project work registry |
| `title` | String | Yes | Canonical non-empty work title |
| `kind` | String | Yes | Exactly `novel` in version 1.0.0 |
| `author` | String | Yes | Canonical author display name, supported by the source/context |
| `aliases` | List of strings | No | Reviewed alternative titles; never used alone as proof of identity |

Identity refers to the literary WORK, not a physical book, ISBN edition,
translation, franchise, film, screenplay or movie-derived graphic novel.

Registered development ID: `work:frank-herbert:dune`. This is a project-local key,
not an external authority identifier and not yet an inserted Work node. Once an
ID is assigned, spelling or display-title corrections must not change it. New
ambiguous works receive a separate registered ID, for example `work:<uuid>`.
Do not regenerate IDs from normalized titles on each run.

Match using title, author, work type and contextual evidence. Merge aliases only
after the identity is resolved. Identical titles with different authors remain
separate. Unknown author or ambiguous work identity keeps the candidate unresolved.
The curated development registry is retained at data/processed/work_registry.jsonl;
it contains four novel identities and must not be rebuilt from scratch on import.

## 4. BASED_ON relationship

Direction: `(:Movie)-[:BASED_ON]->(:Work)`.

Meaning: the selected source text explicitly supports that the film adapts that
literary novel. The relation may represent adaptation of part of a novel; it does
not claim a complete or faithful adaptation. Two films can adapt different parts
of the same Work.

| Property | Type | Required | Meaning |
| --- | --- | --- | --- |
| `assertion_id` | String | Yes | Deterministic ID for the movie-work fact |
| `status` | String | Yes | Exactly `accepted` on graph relationships |
| `evidence_id` | String | Yes | Primary accepted evidence record |
| `evidence_ids` | List of strings | Yes | Unique accepted supporting IDs, including `evidence_id` |
| `schema_version` | String | Yes | `1.0.0` |

Canonical assertion key: JSON array `[movie_tconst, "BASED_ON", work_id]`, encoded
as compact UTF-8 JSON with `ensure_ascii=False`; SHA-256 hex prefixed with
`assertion:sha256:`. The graph relationship is merged by its Movie and Work
endpoints. Repeated imports reuse the same fact and union the evidence IDs; they
do not create another edge or overwrite old evidence. The primary evidence ID is
the first accepted supporting record and remains stable while it is valid.

If evidence is later invalidated, exclude it from the accepted support set and
reassess the fact. A fact with no valid support must not remain an accepted
relationship. Keep invalidated observations in the audit files; never silently
replace the historical extraction output.

## 5. Provenance records outside Neo4j

The following files are PLANNED storage contracts, not files already populated by
Step 4. `docs/question_sources.json` contains feasibility references only and does
not replace these records or a saved corpus.

### SourceDocument: data/raw/documents.jsonl

| Field | Requirement |
| --- | --- |
| `document_id` | `doc:sha256:` plus the SHA-256 hex of exact saved UTF-8 text bytes |
| `source_url`, `title`, `publisher` | Original source identity and human-readable metadata |
| `retrieved_at_utc` | ISO 8601 UTC timestamp of actual retrieval |
| `local_text_path`, `text_sha256` | Project-relative saved text path and full digest |
| `split` | `development` or `evaluation`; final evaluation material stays held out |
| `access_notes` | Access/reuse conditions or limitations actually observed |

Hash the saved text before any further changes. Changed text creates a different
document version and ID even if its URL is unchanged. Keep each referenced version.
Newline/Unicode normalization must occur BEFORE hashing and offset assignment and
must be recorded; never silently normalize the saved document afterward.

### ExtractionRun: outputs/task2/runs/<run_id>/run.json

Required fields: `run_id`, `schema_version`, `started_at_utc`, `method`,
`method_version`, `code_version`, `settings`, `prompt_or_rule_path`,
`prompt_or_rule_sha256`, `input_document_ids`, `raw_output_path`,
`raw_output_sha256`, `model_name`, `model_version`.

`method` is `rule`, `nlp`, `llm` or `hybrid`. Model fields are null when no model
is used; record available model/version information honestly. Each deliberate
execution receives a unique run ID. Reimporting a saved execution reuses that ID.
Keep exact raw outputs before manual correction so reconstruction needs no new
model calls. Manual review/correction is recorded separately, not disguised as
raw automated output. Paths are relative to the project root; credentials must
never be included in this metadata.

### EvidenceCandidate: outputs/task2/evidence.jsonl

Required fields:

- `candidate_index` (the stable index in the saved run output).
- `evidence_id`, `assertion_id`, `movie_id`, `work_id`, `relation_type`.
- `document_id`, `source_url`, `passage_start`, `passage_end`, `passage_text`.
- `movie_mention`, `work_mention`, `context_spans`, `matching_decision`.
- `run_id`, `method`, `status`, `decision_reason`, `review`.

`relation_type` is `BASED_ON`. `passage_start` is inclusive and `passage_end`
exclusive, measured in Python Unicode code points in the saved document text.
Require `document_text[passage_start:passage_end] == passage_text`.
Each context span also has start, end and exact text, using the same coordinate
system. Context spans support coreference and identity checks; they must not add
facts missing from the source. Resolved movie/work IDs can be null on unresolved
candidates; `assertion_id` is null until both identities are resolved.

`matching_decision` records film title/year/director checks, work title/author/type
checks, alternatives considered and the reason for the match or non-match.
`status` is `accepted`, `rejected` or `unresolved`. Only accepted records with
resolved identities can support a graph edge. `review` records review state,
reviewer ID and time when a person reviews or corrects a record; an automatic
acceptance must be labelled as such, not described as human review.

A deterministic `evidence_id` hashes compact UTF-8 JSON containing run ID, document
ID, passage offsets, relation type, resolved IDs (or null), exact mentions and a
candidate index within the run output. Prefix the hex with `evidence:sha256:`.
Reimport the exact saved candidate with the same ID. Distinct runs retain distinct
observations, even when they support the same assertion.

## 6. Admission checklist

Before accepting a BASED_ON fact:

1. Validate record shape, allowed field types and relation direction.
2. Resolve the movie to one existing IMDb ID and the work to one registry ID.
3. Confirm the target is a literary novel, not a film or a movie-derived comic.
4. Check the saved passage and any context spans against the versioned source text.
5. Check that the source supports the adaptation, including negation and context.
   Mere co-occurrence, similar titles or shared cast do not establish it.
6. Resolve the document, execution and evidence IDs and verify their checksums.
7. Retain rejected and unresolved candidates with reasons. Confidence scores alone
   cannot override missing source support or unresolved identity.
8. Merge only accepted facts. Validate one Movie-Work edge per pair and ensure all
   graph evidence IDs resolve to accepted matching records.

Automated acceptance is allowed when these checks pass, but evaluation reference
annotations must be human checked. Preserve output before review and report any
post-correction evaluation separately.

## 7. Relationship boundaries and negative cases

| Source situation | Decision in this minimal model |
| --- | --- |
| Explicitly states film adapts a named novel, with resolved identity | Eligible for BASED_ON after validation |
| States sequel continues adapting the SAME named novel | May link both films to one Work if each claim is supported |
| Only says a film is a sequel | No BASED_ON fact from sequel status alone |
| Only says one film remakes another film | No film-to-Work assertion without independent literary-source evidence |
| Films belong to the same series or share actors | No BASED_ON inference |
| A graphic novel adapts a movie | Opposite adaptation direction and target type; reject for this model |
| Text merely compares a film to a novel or denies an adaptation | Reject the proposed BASED_ON fact |
| Source describes an inspiration without establishing adaptation | Do not upgrade it to BASED_ON; leave unresolved or reject with reason |
| The novel cannot be distinguished from a same-title work | Keep unresolved; do not merge by spelling |

Do not introduce SEQUEL_OF, REMAKE_OF, SAME_SERIES_AS, WROTE, SET_IN or inferred
adaptation relations in schema 1.0.0. Record those observations as out of scope if
encountered, preserving the raw output for analysis.

## 8. Question compatibility

Q1-Q3 continue using the unchanged Task 1 model. Q4 combines Denis Villeneuve's
structured `director` credits and movie years with accepted adaptation facts.
Q5 follows two different movies to the same literary Work, then retrieves each
movie's Task 1 principal credits. Work.title/author/kind and the primary evidence ID
remain available to the runnable queries. Source-document links do not count as
multi-hop domain relationships.

The runnable Q4/Q5 files filter graph relationship status to `accepted`. Their
results still require evidence-file resolution; existence of a non-empty
`evidence_id` by itself is not proof of valid supporting text.

## 9. Constraints and implementation boundary

Movie.tconst, Person.nconst and Work.work_id have uniqueness constraints. scripts/import_text_facts.py validates evidence and atomically merges resolved Movie-to-Work pairs. Required fields, allowed novel kind, evidence IDs, status, direction and pair uniqueness are also checked; a unique constraint alone is insufficient.

docs/schema_contract.json is a field/rule specification, not JSON Schema. Extraction, matching, archived replay, human-checked evaluation, controlled import and before/after query execution are implemented. accepted on extraction/graph records denotes automatic admission with recorded provenance, not human approval. Actual human reference labels are stored separately with reviewer metadata. Task 1 snapshots are preserved.

The .planned Cypher files are historical design artifacts. Use runnable Q4/Q5 files and the current importer. See graph_enrichment_results.md and clean_rebuild.md.
## Development graph extension (9 November 2026)

The original novel-only contract above still applies to the historical extractor,
its reproducible import, and the frozen evaluation. The current development
graph also includes one evidence-backed poem: *Sir Gawain and the Green Knight*
(`work:anonymous:sir-gawain-and-the-green-knight`), linked from *The Green
Knight* (`tt9243804`). It has `kind='poem'`, an empty `author` and
`author_status='anonymous'`. The stable Work ID is tied to this resolved
identity, not inferred from a title alone.

The 25-row import records `import_v2_relation_id`, `relation_type`,
`import_v2_source_sha256` and `import_v2_evidence_json` on the existing
`BASED_ON` edge type. The `relation_type` property distinguishes
`adaptation_of` and `loose_adaptation_of` where the v2 source supplies that
detail. It does not create parallel edges. See
[v2 import and query verification](import_v2_query_verification.md).

