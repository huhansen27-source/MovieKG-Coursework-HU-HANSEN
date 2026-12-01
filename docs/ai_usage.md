# AI Assistance and Human Responsibility

Student: HU HANSEN. Human reviewer name recorded in annotation decisions: HANSEN HU.
Documented work: 23-24 October 2026. Machine manifests use explicit UTC timestamps. This disclosure describes the visible project session, not an independently audited complete account history.

## Tools, versions and roles

| Tool / component | Available version | Role |
| --- | --- | --- |
| ChatGPT / Codex assistant | Exact backend model identifier, weights and generation settings were not exposed in the session | Planning, code, schema/query drafting, source-context inspection, documentation, annotation guidance, error analysis and execution assistance |
| Python | 3.11.9 | Imports, checks, deterministic extraction, evaluation and exports |
| Neo4j | Enterprise 2026.10.0 | Local graph storage and Cypher execution |
| Neo4j Python driver | 6.4.1 | Database access |
| Rule extractor | 1.0.2 in frozen final comparison | Baseline and expanded-cue methods |
| pandas | 3.0.3 observed locally | Original IMDb preprocessing, not required by snapshot reconstruction |
| FastAPI / Uvicorn | 0.162.0 / 0.54.0 observed locally | Optional existing application, not evaluation methods |

The historical controlled comparison uses deterministic rules. The later held-out benchmark also evaluates local Qwen3.5-9B and a screened Qwen variant. The model digest, Ollama version, decoding settings and raw responses are retained in the fresh evaluation archive. The archived replay uses the frozen predictions.

## Reproducible extraction settings

Baseline cue: based on. One controlled change adds adapted from, adapts and adaptation of. Both methods share sentence/object boundaries, type checks, negation/hypothesis guards, title/year movie matching, closed development registry and scoring policy. Rules and exact implementation copies are pinned under outputs/task2/evaluation/frozen_code and each prediction archive. Run IDs, UTC dates, Python version, code/input hashes, settings and raw outputs are preserved in run.json.

Development import run: 20261023T214715Z_e16c7667_improved.
Frozen evaluation methods: 20261023T214900Z_c4b2939d_baseline and 20261023T214900Z_c4b2939d_improved.
Archive manifests, not this narrative, are authoritative for exact execution times/settings.

## Actual user instructions: examples

The instructions below are English translations of user instructions from the project session.

| User instruction (English translation) | Resulting role |
| --- | --- |
| The project should be in English. | English project documentation and outputs |
| Review whether the project meets requirements from the teacher's perspective. | Requirement-to-evidence audit |
| Start human review and annotation. | Human review workflow and source paragraphs |
| Import evidence-supported text facts into the original graph; run five questions and compare before/after. | Controlled development-fact import and query execution |
| Resolve document contradictions, add AI disclosure and submission index, then perform a full empty-database rebuild in sequence. | Final documentation and independent reconstruction |

Internal system instructions, exact assistant backend settings and a full provider-side prompt log are not available as project artifacts. The project does not claim to reproduce the assistant conversation as model inference. Reconstruction instead uses saved deterministic code, source data, accepted evidence and exact outputs.

## Human reference checks and AI assistance

HANSEN HU reviewed 30 Task 1 sampled comparisons shown as source CSV excerpts beside saved graph audit values. This was a chat-based source/saved-graph check, not direct human opening of the entire CSV or independent querying of the live database.

For Task 2 the human read every held-out paragraph in full, proposed all target mentions, identities and relations, and explicitly confirmed empty sets and corrections. AI identified possible omissions, explained scope, normalized exact spans and serialized code-point offsets. Corrections were shown to the human for approval. Thus reference annotation is AI-assisted and human checked, not unaided independent annotation, independent second-human adjudication or measured inter-annotator agreement.

Per-passage confirmation records and previous gold versions are retained. No frozen machine prediction was displayed to the reviewer or copied into the gold, and the final labels were not used to tune the frozen methods. The model/registry/scoring freeze and prediction hashes precede the human labels.

Representative actual human decision:
- The reviewer identified film mentions Persuasion, It and The film, Jane Austen's novel description and the adaptation evidence.
- The assistant explained that the parenthetical movie year is identity context rather than literal title span.
- The human explicitly confirmed completion before the reference was approved.

Further cases include confirming both repeated it occurrences in The Secret Garden and excluding film-series references from single-Movie entities. The approved per-passage decisions are retained in the gold annotation files. The original conversation archive remains in the project working records.

## Factual grounding, checking and limitations

IMDb source CSVs and attributed saved source text are factual evidence. AI-created prose is not cited as evidence for graph facts. Novel registry curation and development admission include assistant inspection plus automatic guards; they are not mislabeled human development gold.

Verification includes exact archived replay, input/output hashes, source/span/type/identity checks, unresolved decisions, full original structured-content comparisons, repeat imports, independent CSV query joins and same-sample metrics. Original predictions and the two overlong development Work spans are retained with caveats.

Held-out grounded-relation F1 remains zero; no development import or human correction is used to inflate this result. The student remains responsible for understanding the schema, source trace, matching decisions, queries, errors and rebuild at the individual defense.
