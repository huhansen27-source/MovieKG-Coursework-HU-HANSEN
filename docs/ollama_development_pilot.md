# Local Qwen3.5 development pilot

HU HANSEN | 7 November 2026

The project used the existing F-drive `qwen3.5:9b` model through Ollama 0.40.15. The local runtime reported Q4_K_M quantization and an 8,192-token context. The model loaded on the RTX 4060 Laptop GPU. The server listened only on `127.0.0.1:11434`, with cloud features disabled. Ollama maintains its model store at startup; a writable scratch copy was used so the F-drive model store could remain intact. The scratch model copy is not a submission artifact.

## First pilot: The Wonder

The request covered three saved development paragraphs and finished in 78.407 seconds, including cold startup, with 1,060 prompt tokens and 704 output tokens. Three entity records and two supported relation records were returned. The grounded copy passed structural and exact-quote checks after seven uniquely identifiable quotes were re-anchored. Re-anchoring only changes character offsets and is recorded separately from the raw response.

| Paragraph | Contextual rules | Qwen output |
| --- | --- | --- |
| Lead | Accepted with canonical author Emma Donoghue | Supported with the surname Donoghue; full author resolution was missing. |
| Plot | No candidate | No relation. |
| Production | Development-stage identity unresolved | Marked supported with an excerpt from the casting announcement, no author, and no bridge to the lead. |

The production paragraph may contribute to a human-approved claim when the saved lead explicitly connects it to the finished film and novel. Qwen's cited evidence omitted that bridge. These are source-level development diagnostics, not independent accuracy measurements or new graph facts.

First run: `outputs/task2/expansion50/llm_development/ollama_runs/20261107T065846758959Z/`. The run directory contains the request, raw response, grounded response, offset corrections and validation record.

## Contrast cases after Windows reconnect

The same model digest and decoding settings were used for three development films (ten passages, including one supplementary excerpt). All three requests completed, and all raw JSON responses were retained. One response passed full structural and exact-span validation. The other two were marked `needs_review`; neither was counted as a completed extraction or as having no relation.

| Case | Contextual rules | Raw Qwen output and audit | Exact-span validation |
| --- | --- | --- | --- |
| Pinocchio (2022) | Wikipedia remake chain unresolved; separate Literary Hub excerpt accepted | Marked both sources supported. The Wikipedia assertion incorrectly transfers the older film's adaptation to the remake. The direct excerpt is relevant, but the copied quote changed the source apostrophe, and repeated title mentions lacked valid offsets. | Needs review |
| The Amateur (2025) | Lead accepted; 2006 project unresolved | Correctly identifies the lead's relationship to Robert Littell's 1981 novel, although it does not provide the canonical novel title. Incorrectly marks the 2006 project's mention supported for the 2025 film. | Passed after seven offset re-anchors |
| Black Bag (2025) | No adaptation candidate in the saved text | Returned no adaptation record. An incorrect offset for the repeated phrase `the film` made the entity span ambiguous. | Needs review |

Second run: `outputs/task2/expansion50/llm_development/ollama_runs/20261107T070611904028Z/`. Recorded request times were 89.313 seconds for Pinocchio, 17.890 seconds for The Amateur and 6.375 seconds for Black Bag. A normal server completion and a valid quote are separate checks from correct relation attribution. In particular, The Amateur passed exact-span validation while still containing a semantic error.

These cases motivated per-record grounding and source-level screening. The [completed 30-film development comparison](ollama_full_development_comparison.md) documents the subsequent run and keeps raw model outputs separate from the derived screening decisions. No independent evaluation texts were accessed and no graph writes were performed.

To reproduce the contrast batch from `MovieKG-Coursework` with local Ollama already running:

```powershell
python scripts/run_ollama_development.py --movie-id tt4593060 --movie-id tt0899043 --movie-id tt30988739
```
