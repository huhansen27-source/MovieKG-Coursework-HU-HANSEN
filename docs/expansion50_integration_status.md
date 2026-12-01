# 50-film expansion checkpoint — 6 November 2026

This supplements the original completed 25-film experiment and does not replace frozen results. The subsequent human audit is complete: [human-review integration results](expansion50_human_review_results.md) record Work=23, BASED_ON=25, corpus Q4=27 paths and Q5=2 pairs as of 7 November 2026. Its latest run is identified by `outputs/task2/expansion50/human_review_28/latest_execution.json`. The thirteen-fact integration and blocked execution below are earlier checkpoints, not the latest graph counts.

## Earlier thirteen-fact execution

The user configured the documented PowerShell opt-out and restarted the execution application. The new process inherited `POWERSHELL_TELEMETRY_OPTOUT=1`; database preflight passed and integration completed in `outputs/task2/expansion50/execution/20261106T204851388309Z/`. The graph now has 19 Work nodes and 21 BASED_ON relationships. Repeat import created zero nodes and zero relationships. Full original structured-content checks, independent query joins and relation evidence checks passed. Original frozen inputs/methods and 28 locked prediction artifacts passed post-integration hash checks. Corpus-wide Q4 paths increased 8 to 23 (21 distinct films); Q5 shared-novel pairs increased 1 to 2. The original five fixed-query answers remain unchanged. `outputs/task2/expansion50/latest_execution.json` identifies the archived run, snapshots, CSV/JSON results and input archive.

## Verified preparation

- The formal manifest preserves all original 25 films and adds 25: 30 development and 20 evaluation films.
- Seven original development films were recovered; conditional substitutes remain reserves.
- All 50 IMDb IDs, titles and years match the Task 1 export and passed live database preflight.
- HU HANSEN approved 13 development adaptation facts, resolving to 12 novels. The two Pinocchio films share one Work identity.
- All 46 retained passage hashes pass verification. Fact approval does not imply exhaustive mention annotation of every passage.
- Original frozen methods, original development/evaluation inputs and locked prediction artifacts pass hash verification.
- This is human-confirmed development curation, separate from frozen extractor predictions. No new evaluation prose was collected or used for tuning.

## Historical blocked execution

Verified preflight counts: Movie 123,293; Person 745,175; PARTICIPATED_IN 1,538,570; Work 7; BASED_ON 8.

Execution directory: `outputs/task2/expansion50/execution/20261106T203630442165Z/`.

The attempted apply reached full structured-content checks for movies and persons. Automatic approval review then rejected execution because the environment unexpectedly attempted HTTPS to an untrusted Visual Studio telemetry host with an unverified payload. No workaround or indirect retry was attempted. The external request has not been attributed to a specific environment component.

Only a status file is present for that earlier attempt. It has no completed import receipt, graph snapshot or query comparison and is not counted as successful. Live state was rechecked before the later successful run.

## Prepared implementation

`scripts/integrate_expansion50.py` defaults to read-only preflight. Its explicit apply mode archives before-state results, validates full structured content, atomically imports reviewed development facts, tests repeat-import idempotence, runs queries, and compares results against independent CSV joins. This workflow passed in the later successful run. Credentials are not embedded in this script; it uses environment settings or reads existing local settings without executing or printing backend source. The driver uses loopback Bolt with telemetry disabled.

The original five queries remain unchanged. Supplementary parameterized queries are:

- `queries/q4_corpus_literary_adaptations.cypher`: all directors within the formal corpus.
- `queries/q5_corpus_shared_novels.cypher`: all shared novels within the formal corpus, with principal staff.

Both require `movie_ids` from `data/processed/corpus_manifest_50.csv`. Their broader scope must be distinguished from the original Denis Villeneuve and Dune-only questions. Missing graph edges are not proof of no real-world adaptation.

## Remaining work

The extension has not undergone an empty-database rebuild. The subsequent [automatic development stage](expansion50_automatic_development.md) completed 90 full paragraphs across 30 films and separate baseline/improved runs (plus 6 retained excerpts). A justified new method, any planned LLM comparison, additional human annotation and independent new evaluation remain outstanding. Completed development-fact integration and development extraction do not complete the expanded evaluation plan.

## Historical telemetry diagnosis

The user subsequently supplied a Neo4j Query screenshot showing Work=7 and BASED_ON=8 in the `neo4j` database, matching the earlier preflight counts. This does not establish a full content check, but shows that the expected expansion counts were absent at that checkpoint.

Read-only environment checks found PowerShell Core 7.6.9, a bundled `Microsoft.ApplicationInsights.dll`, no PowerShell profile, and no `POWERSHELL_TELEMETRY_OPTOUT` value at process, user or machine scope. The project inspection found no Visual Studio/Application Insights instrumentation in the integration code; its Neo4j driver already has telemetry disabled. PowerShell telemetry is therefore a plausible source, not a confirmed exclusive cause.

Microsoft documents Application Insights telemetry and the supported opt-out variable here:
https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_telemetry?view=powershell-7.6

The documented mitigation is `POWERSHELL_TELEMETRY_OPTOUT=1` set before starting PowerShell. No user/machine settings were changed by the assistant during diagnosis. The user subsequently configured the variable and restarted the application. The new process inherited the opt-out, read-only preflight passed, and the later integration ran to completion. This does not establish PowerShell as the exclusive cause of the earlier external request.
