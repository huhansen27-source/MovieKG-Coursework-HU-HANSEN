# Contextual development method and LLM preparation

HU HANSEN | 7 November 2026. Preparation checkpoint before model connection; final methods are not frozen. See the subsequent [local Qwen pilot](ollama_development_pilot.md) for actual inference and contrast cases.

## Method changes

The new module is separate from the original frozen v1.0.2 code. It preserves parenthetical titles and initials during sentence splitting; detects based upon; matches explicit same-name novels, author/year references and source-scoped links; resolves prior book references and explicitly named first novels; and preserves exact context offsets.

Entity reference data were enriched only from development review: explicit title/author aliases, publication years and a known nonfiction type. This is a gazetteer of work identities, not a hardcoded movie-to-work answer table. No review item IDs or accepted movie/work mappings occur in the extraction algorithm.

Remake chains are not treated as transitive. Early development-project identity stays unresolved without explicit attribution. Unknown and ambiguous identities stay unresolved. The approved graph is unchanged by this experiment.

## Development diagnostics

All methods below use the same 96 saved documents (90 complete paragraphs plus 6 excerpts) from 30 development films. The contextual method also changes reference data and multiple processing components, so this is not a controlled one-component ablation.

| Method | Candidates | Accepted automatically | Rejected | Unresolved | Distinct accepted pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline v1.0.2 | 25 | 7 | 0 | 18 | 7 |
| improved v1.0.2 | 47 | 18 | 1 | 28 | 12 |
| context 2.0.0-dev3 | 48 | 33 | 2 | 13 | 25 |

The contextual method overlaps all 17 positive development pairs from the recent human audit. Those positives were used during development and are not exhaustive gold. This is not recall, precision, F1 or independent evidence of superiority. Automatically accepted rows are not newly human-approved source spans.

The three protected audit examples remain unresolved: A Man Called Otto remake chain, Pinocchio 2022 Wikipedia remake chain, and The Amateur 2006 project. Existing direct evidence for some of these film/work pairs remains independently valid.

Both raw outputs and intermediate development versions are preserved. The latest run is `outputs/task2/expansion50/context_development_v2/runs/20261106T213706Z_a1be8415`. Its input documents, registry, type references, movie snapshot, code, raw candidates, exact context evidence and three decision files are pinned. Exact replay and input/output hashes passed. Thirteen contextual-rule tests and six LLM contract tests passed. Original frozen data and 28 locked prediction artifacts passed checks.

## LLM experiment preparation

Thirty provider-neutral requests are prepared, one per development movie, covering all 96 documents. They contain source texts and movie metadata, without human decisions or accepted relation pairs. The prompt requires exact character-offset evidence, separate work identity and relationship certainty, negative/loose qualifiers, and explicit treatment of remake chains and project ambiguity.

The response validator checks document coverage, movie-ID scope, JSON fields and exact source/context spans. Raw responses are preserved before validation. Passing these checks does not prove semantic correctness or authorize graph import. Six synthetic contract tests exercise invented quotes, wrong offsets, omitted documents, foreign context and invented IDs; they are not model outputs.

No configured API credential names, Ollama executable or active Ollama/LM Studio default endpoints were detected. No model was called or downloaded. Provider, endpoint/model identifier and locally supplied authentication (where needed) must be chosen before actual execution. Do not place API keys in source code, reports or chat.

Prepared requests: `outputs/task2/expansion50/llm_development/requests.jsonl`. Preparation metadata explicitly records model=null and zero API calls. This workflow currently prepares requests and validates locally retained responses; a provider execution adapter will be implemented after the backend is selected.

## Next experimental steps

Run an actual configured LLM pilot on development text, compare its unedited output against the same review policy, and document its model/settings/latency/cost. Complete necessary development review and controlled comparisons before deciding on the final method.

Freeze code, prompt, registry, settings, corpus-selection and scoring policy before fetching the 10 newly reserved evaluation films. The original 10 evaluation films have already been seen and cannot establish independence for this newly tuned method; report them separately from the fresh evaluation group. No new evaluation prose has been collected in this step. Independent metrics and a clean rebuild of the expanded graph remain outstanding.
