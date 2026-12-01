# Five-Film Development Corpus

Status: Step 5 source collection only. No Work nodes, BASED_ON facts, extraction
outputs or human evaluation annotations are produced here.

| Movie | IMDb ID | Baseline year | Source prose location |
| --- | --- | --- | --- |
| Dune: Part One | tt1160419 | 2021 | Lead: title and novel-adaptation clause |
| Dune: Part Two | tt15239678 | 2024 | Lead: title and two-part novel-adaptation clause |
| The White Tiger | tt6571548 | 2021 | Lead: title and novel-adaptation clause; original body link retained |
| Enola Holmes | tt7846844 | 2020 | Lead: author/novel-series clause; Production: specific adapted book |
| The Pale Blue Eye | tt14138650 | 2022 | Lead: title/year and novel-adaptation clause |

## Files and format

- `documents.jsonl`: exactly five records, with content-addressed document IDs,
  movie IDs, source and revision URLs, retrieval date, exact text, hashes, language,
  attribution/license and development split.
- `texts/<movie_id>.txt`: exact saved English prose excerpts.
- `texts/<movie_id>.source.json`: the matching complete metadata record.
- `pilot_selection.json`: source-inspection notes and candidate literary targets.
- `ATTRIBUTION.md`: CC BY-SA 4.0 notices and article/contributor attribution.
- `corpus_validation.json`: actual file-integrity and baseline-identity checks.

All movie years and IDs are checked against `task1-rebuild-check`, not inferred
from article titles. For The Pale Blue Eye, the baseline/theatrical year is 2022,
while its Netflix release was in 2023.

The source prose explicitly discusses adaptation. Some clauses refer to a novel
by year or use an anaphoric subject. Original body hyperlinks and article context
are recorded separately for future matching; missing prose was not filled in by a
model. Enola Holmes adapts The Case of the Missing Marquess; the series name itself
is not the individual target Work.

## Selection and limitations

These are SHORT excerpts of 10-24 words per film, not whole paragraphs or full
article downloads. Every saved substring comes from article body prose. The
`source_passages` array records which separate source locations were selected and
their offsets in the saved text. Blank lines delimit those selections; they do not
claim the fragments were contiguous in the original page. No infobox entries are
used as textual evidence. `text` must be identical to the saved UTF-8 text file.

This deliberately small positive pilot supports implementation smoke checks. It
cannot establish extraction accuracy, recall, generalization or a representative
error rate. Collect richer contexts and negative/ambiguous examples for later
experiments, and reserve separate documents for final evaluation. All five texts
are marked `development` because they have already been inspected during design.
Candidate work metadata records source inspection, not automated extraction or
human-checked gold labels. No graph fact is inserted solely from that metadata.

## Reproducibility

`python scripts/build_pilot_corpus.py` can materialize the frozen excerpt selections
in a fresh copy lacking this corpus. It is an offline snapshot builder, not a
web scraper; it preserves the original acquisition timestamp and refuses to
overwrite existing metadata. It does not claim that a later run refetched the web.
Source revision URLs and exact saved bytes allow later inspection independently
of changes to current articles.

Run integrity and graph identity checks from the project root:

```powershell
python scripts/validate_pilot_corpus.py --database task1-rebuild-check
```

Use NEO4J_PASSWORD or the interactive prompt. See ATTRIBUTION.md before copying or
redistributing source excerpts.
