"""Export a portable Task 1 CSV baseline with counts and SHA-256 checksums."""
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import neo4j
from neo4j import GraphDatabase
from graph_io import ROOT, parser, password, statistics

JOBS = [
    ('Movie', 'movies_nodes.csv', ['tconst', 'title', 'year', 'genres'],
     'MATCH (m:Movie) RETURN m.tconst AS tconst,m.title AS title,m.year AS year,m.genres AS genres ORDER BY tconst'),
    ('Person', 'persons_nodes.csv', ['nconst', 'name', 'birthYear'],
     'MATCH (p:Person) RETURN p.nconst AS nconst,p.name AS name,p.birthYear AS birthYear ORDER BY nconst'),
    ('PARTICIPATED_IN', 'movie_person_edges.csv', ['tconst', 'nconst', 'role'],
     'MATCH (p:Person)-[r:PARTICIPATED_IN]->(m:Movie) RETURN m.tconst AS tconst,p.nconst AS nconst,r.role AS role ORDER BY tconst,nconst,role'),
]


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    p = parser(__doc__)
    p.add_argument('--output-dir', type=Path, default=ROOT / 'outputs' / 'task1')
    args = p.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any((out / name).exists() for name in [j[1] for j in JOBS] + ['baseline_manifest.json']):
        p.error('Baseline already exists. Choose a new --output-dir to preserve it.')
    started = time.monotonic()
    files = []
    with GraphDatabase.driver(args.uri, auth=(args.user, password())) as driver:
        driver.verify_connectivity()
        with driver.session(database=args.database, fetch_size=10000) as session:
            before = statistics(session)
            for kind, name, fields, query in JOBS:
                target = out / name
                temporary = target.with_suffix('.csv.tmp')
                count = 0
                with temporary.open('w', encoding='utf-8', newline='') as stream:
                    writer = csv.writer(stream)
                    writer.writerow(fields)
                    for record in session.run(query):
                        writer.writerow([record[field] for field in fields])
                        count += 1
                        if count % 250000 == 0:
                            print(f'{name}: {count:,} rows', flush=True)
                if count != before[kind]:
                    raise RuntimeError(f'Export row count mismatch for {kind}')
                os.replace(temporary, target)
                files.append({'file': name, 'type': kind, 'rows': count, 'columns': fields,
                              'bytes': target.stat().st_size, 'sha256': sha256(target)})
                print(f'EXPORTED {name}: {count:,} rows', flush=True)
            after = statistics(session)
            if before != after:
                raise RuntimeError('Graph counts changed during export. Repeat into a new directory.')
    manifest = {
        'baseline': 'Task 1 structured movie knowledge graph',
        'exported_at_utc': datetime.now(timezone.utc).isoformat(),
        'database': args.database, 'python_version': platform.python_version(),
        'neo4j_driver_version': neo4j.__version__, 'counts': after, 'files': files,
        'scope': 'Movie and Person columns listed above, and PARTICIPATED_IN roles. Not a full DBMS backup.',
        'consistency': 'Export while no other graph writes run. Counts checked before and after; not a transactional snapshot.',
        'rebuild': 'python scripts/import_structured.py --data-dir outputs/task1',
    }
    (out / 'baseline_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'BASELINE_EXPORT_COMPLETE: {time.monotonic() - started:.1f}s', flush=True)


if __name__ == '__main__':
    main()
