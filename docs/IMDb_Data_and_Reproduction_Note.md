# IMDb Data Access, Cleaning and Reproduction

**HU HANSEN · Movie Knowledge Graph coursework**

The submission provides source code, validation reports, dataset fingerprints and recorded query results. The IMDb-derived CSVs are kept locally for review and demonstration. For an independent check, obtain the source files directly from IMDb and follow the procedure below, subject to IMDb’s usage terms. IMDb updates the source files daily. A new download supports a fresh reconstruction of the structured graph. Exact replay of the archived results requires inputs with the original SHA-256 values. The download date of the original upstream TSVs was not recorded. [IMDb dataset documentation](https://data.imdb.com/non-commercial-datasets/) · [IMDb usage terms](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX)

## 1. Download the source files

| Official file | Columns used |
| --- | --- |
| [title.basics.tsv.gz](https://datasets.imdbws.com/title.basics.tsv.gz) | `tconst`, `titleType`, `primaryTitle`, `startYear`, `genres` |
| [title.principals.tsv.gz](https://datasets.imdbws.com/title.principals.tsv.gz) | `tconst`, `nconst`, `category` |
| [name.basics.tsv.gz](https://datasets.imdbws.com/name.basics.tsv.gz) | `nconst`, `primaryName`, `birthYear` |

Save these files locally in a separate working directory. Record the UTC download date and SHA-256 values of the three archives. Decompress each archive into its corresponding `.tsv` file in the same directory. The source format is a UTF-8 TSV with a header. IMDb uses `\N` for missing values. [IMDb download index](https://datasets.imdbws.com/)

## 2. Filter and clean the three tables

1. **Films.** Retain entries with `titleType = movie` and a numeric `startYear` of at least 2020. Exclude unknown release years. Validate the retained years as integers. The structured import has no upper-year cutoff. The fixed queries that specify 2020–2025 apply their own year filters.
2. **Principal credits.** Keep credit rows whose `tconst` belongs to the filtered films. Retain the person ID `nconst` and the principal credit `category`. Coverage is limited to IMDb principal credits.
3. **People.** Retain records whose `nconst` appears in the filtered credits, with `primaryName` and `birthYear`. The selection uses person IDs and applies no birth-year cutoff.
4. **IDs and missing values.** Require unique, nonempty `tconst` and `nconst` values in their respective node tables. Normalize integral year values. Preserve unknown birth years and source display fields as null values. Count missing titles and names without guessing replacements.
5. **Relationship keys.** Deduplicate only identical `(tconst, nconst, category)` keys. Retain separate roles for the same person and film. Exclude distinct keys with missing movie or person endpoints. Log the IDs, category and original CSV record number. Flag any missing credit category as a source error.
6. **Import files.** Write UTF-8 CSVs with the graph headers below. Record the source row count, repeated keys, excluded endpoint keys and retained edges in `cleaning_report.json`.

| Import file | CSV headers |
| --- | --- |
| `movies_nodes.csv` | `tconst,title,year,genres` |
| `persons_nodes.csv` | `nconst,name,birthYear` |
| `movie_person_edges.csv` | `tconst,nconst,role` |

### Run the preparation on Windows

Run these commands in PowerShell from the repository root. Replace the sample path with the directory holding the three decompressed TSVs.

```powershell
$projectRoot = (Get-Location).Path
$sourceDir = 'C:\MovieKG\IMDbReview'
$cleanDir = Join-Path $sourceDir 'cleaned'
python -m pip install pandas -r requirements-coursework.txt

Push-Location -LiteralPath $sourceDir
try {
    python (Join-Path $projectRoot 'preprocess.py')
    if ($LASTEXITCODE -ne 0) { throw 'IMDb preprocessing failed.' }
} finally {
    Pop-Location
}
python scripts/clean_imdb_snapshot.py --source-dir $sourceDir --output-dir $cleanDir
```

The [source filter](../preprocess.py) writes three intermediate CSVs beside the TSVs. The [cleaner](../scripts/clean_imdb_snapshot.py) writes a separate directory for the import-ready CSVs, the exception log and the cleaning report. Use a new directory for each run.

## 3. Check and import the new snapshot

1. Check that `source_rows − repeated_keys − absent_endpoint_keys = imported_edges`. Review the exception CSV and the missing title and name counts.
2. Start Neo4j locally and create or select a separate empty review database. The commands below use the example name `moviekgfresh`. The importer accepts the local password from the environment or an interactive prompt.
3. Compare the import report’s `Movie`, `Person` and `PARTICIPATED_IN` counts with `cleaning_report.json`. Run the second command against the same review database. It should report zero newly created nodes and relationships.
4. Run the fixed Q1–Q3 [Cypher queries](../queries/) against the review database and record the results under the new snapshot date. The structured import supplies the credits used by Q1–Q3. Q4–Q5 also require the reviewed literary adaptation relationships.

```powershell
python scripts/import_structured.py --data-dir $cleanDir --database moviekgfresh --report (Join-Path $cleanDir 'import_report.json')
python scripts/import_structured.py --data-dir $cleanDir --database moviekgfresh --report (Join-Path $cleanDir 'reimport_report.json')
```

## 4. Review the archived results and exact-replay inputs

The reported baseline contained **123,293 movies, 745,175 people and 1,538,570 participation edges**. Its 1,554,278 filtered credit rows included 15,443 repeated keys and 265 distinct keys with absent endpoints. The audit recorded one missing film title and one missing person name. Those two values remain null. Record counts from a fresh download separately. [Task 1 audit](../outputs/task1/checks/data_quality_findings.md)

The three original filtered CSVs support the independent Q1–Q3 source checks. The exact v2 graph rebuild verifies the three original baseline CSVs under `outputs/task1/` before applying the reviewed literary adaptation supplement. The frozen held-out scorer also verifies the pinned baseline movie CSV. Compare any proposed exact-replay input with the [snapshot manifest](../snapshot_manifest.json). The [archived rebuild](../outputs/full_rebuild_v2/latest_run.json), [recorded query results](../outputs/submission_evidence/formal_before_after.csv) and [held-out evaluation report](fresh_evaluation_10.md) can be reviewed directly from this repository.
