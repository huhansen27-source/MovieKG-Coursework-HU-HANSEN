"""Prepare import-ready MovieKG CSVs from the outputs of preprocess.py."""

import argparse
import csv
import json
from pathlib import Path
import tempfile


def nullable(value):
    return "" if value in ("", r"\N") else value


def year(value):
    value = nullable(value)
    if not value:
        return ""
    number = float(value)
    if not number.is_integer():
        raise ValueError(f"Expected an integral year, got {value!r}")
    return str(int(number))


def nodes(source, destination, id_field, old_name, new_name, fields):
    ids = set()
    missing_names = 0
    with source.open(encoding="utf-8-sig", newline="") as src, destination.open(
        "w", encoding="utf-8", newline=""
    ) as dest:
        reader = csv.DictReader(src)
        writer = csv.writer(dest)
        writer.writerow((id_field, new_name, *(label for _, label, _ in fields)))
        for row in reader:
            item_id = nullable(row[id_field])
            if not item_id or item_id in ids:
                raise ValueError(f"{source.name}:{reader.line_num}: missing or duplicate {id_field}")
            ids.add(item_id)
            name = nullable(row[old_name])
            missing_names += name == ""
            writer.writerow((item_id, name, *(convert(row[field]) for field, _, convert in fields)))
    return ids, missing_names


def credits(source, destination, exceptions, movies, people):
    counts = dict(source_rows=0, repeated_keys=0, absent_endpoint_keys=0, imported_edges=0)
    seen = set()
    with source.open(encoding="utf-8-sig", newline="") as src, destination.open(
        "w", encoding="utf-8", newline=""
    ) as dest, exceptions.open("w", encoding="utf-8", newline="") as excluded:
        accepted = csv.writer(dest)
        log = csv.writer(excluded)
        accepted.writerow(("tconst", "nconst", "role"))
        log.writerow(("source_record", "tconst", "nconst", "role", "missing_movie", "missing_person"))
        for index, row in enumerate(csv.DictReader(src), start=2):
            movie, person, role = (nullable(row[field]) for field in ("tconst", "nconst", "category"))
            key = (movie, person, role)
            counts["source_rows"] += 1
            if not role:
                raise ValueError(f"{source.name}:{index}: missing credit category")
            if key in seen:
                counts["repeated_keys"] += 1
                continue
            seen.add(key)
            missing_movie, missing_person = movie not in movies, person not in people
            if missing_movie or missing_person:
                counts["absent_endpoint_keys"] += 1
                log.writerow((index, *key, missing_movie, missing_person))
                continue
            accepted.writerow(key)
            counts["imported_edges"] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.source_dir.resolve(), args.output_dir.resolve()
    if output.exists():
        parser.error("--output-dir must be a new directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "snapshot"
        stage.mkdir()
        movies, missing_titles = nodes(
            source / "movies_nodes.csv", stage / "movies_nodes.csv", "tconst",
            "primaryTitle", "title", (("startYear", "year", year), ("genres", "genres", nullable)),
        )
        people, missing_names = nodes(
            source / "persons_nodes.csv", stage / "persons_nodes.csv", "nconst",
            "primaryName", "name", (("birthYear", "birthYear", year),),
        )
        counts = credits(source / "movie_person_edges.csv", stage / "movie_person_edges.csv",
                         stage / "source_edges_missing_endpoints.csv", movies, people)
        report = {"movies": len(movies), "people": len(people), "missing_movie_titles": missing_titles,
                  "missing_person_names": missing_names, **counts}
        (stage / "cleaning_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        stage.rename(output)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
