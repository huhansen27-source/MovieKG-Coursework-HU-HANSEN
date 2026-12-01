"""Import validated structured records in batches using unique IDs and MERGE."""


import csv
from datetime import datetime, timezone
import itertools
import json
from pathlib import Path
import time
from neo4j import GraphDatabase
from graph_io import ROOT, parser, password, statistics


JOBS = [

    ('movies_nodes.csv', ['tconst', 'title', 'year', 'genres'],
     {'title': 'primaryTitle', 'year': 'startYear'}, ['tconst'],
     'UNWIND $rows AS row MERGE (m:Movie {tconst:row.tconst}) '
     'SET m.title=row.title,m.year=toInteger(toFloat(row.year)),m.genres=row.genres RETURN count(*) AS processed'),

    ('persons_nodes.csv', ['nconst', 'name', 'birthYear'],
     {'name': 'primaryName'}, ['nconst'],
     'UNWIND $rows AS row MERGE (p:Person {nconst:row.nconst}) '
     'SET p.name=row.name,p.birthYear=toInteger(toFloat(row.birthYear)) RETURN count(*) AS processed'),

    ('movie_person_edges.csv', ['tconst', 'nconst', 'role'],
     {'role': 'category'}, ['tconst', 'nconst', 'role'],
     'UNWIND $rows AS row MATCH (p:Person {nconst:row.nconst}) MATCH (m:Movie {tconst:row.tconst}) '
     'MERGE (p)-[:PARTICIPATED_IN {role:row.role}]->(m) RETURN count(*) AS processed'),
]


def write_batch(tx, query, rows):
    """Merge one batch and roll back if any expected endpoint is missing."""
    result = tx.run(query, rows=rows)
    processed = result.single()['processed']
    counters = result.consume().counters
    if processed != len(rows):
        raise ValueError('Missing or duplicated relationship endpoints; current batch rolled back.')
    return counters.nodes_created, counters.relationships_created


def main():
    p = parser(__doc__)
    p.add_argument('--data-dir', type=Path, default=ROOT / 'outputs' / 'task1')
    p.add_argument('--batch-size', type=int, default=5000)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    from local_graph_network import install
    install(args.uri)
    if args.batch_size < 1:
        p.error('--batch-size must be positive')


    for name, fields, aliases, _, _ in JOBS:
        with (args.data_dir / name).open(encoding='utf-8-sig', newline='') as stream:
            headers = csv.DictReader(stream).fieldnames or []
            missing = [k for k in fields if k not in headers and aliases.get(k) not in headers]
            if missing:
                raise ValueError(f'{name}: missing columns {missing}')

    started = time.monotonic()
    report = {'started_at_utc': datetime.now(timezone.utc).isoformat(),
              'database': args.database, 'data_directory': str(args.data_dir.resolve()),
              'batch_size': args.batch_size, 'files': []}


    with GraphDatabase.driver(args.uri, auth=(args.user, password()), telemetry_disabled=True) as driver:
        driver.verify_connectivity()
        with driver.session(database=args.database) as session:
            report['counts_before'] = statistics(session)
            session.run('CREATE CONSTRAINT movie_tconst IF NOT EXISTS FOR (m:Movie) REQUIRE m.tconst IS UNIQUE').consume()
            session.run('CREATE CONSTRAINT person_nconst IF NOT EXISTS FOR (p:Person) REQUIRE p.nconst IS UNIQUE').consume()
            for name, fields, aliases, required, query in JOBS:
                count = created_nodes = created_relationships = 0
                with (args.data_dir / name).open(encoding='utf-8-sig', newline='') as stream:
                    reader = csv.DictReader(stream)
                    while True:
                        raw = list(itertools.islice(reader, args.batch_size))
                        if not raw:
                            break
                        rows = []
                        for line, record in enumerate(raw, start=count + 2):
                            row = {k: record[k] if k in record else record[aliases[k]] for k in fields}

                            row = {k: None if v in ('', '\\N') else v for k, v in row.items()}
                            if any(not row[k] for k in required):
                                raise ValueError(f'{name}:{line}: missing required ID or role')
                            for k in ('year', 'birthYear'):
                                if row.get(k) is not None and not float(row[k]).is_integer():
                                    raise ValueError(f'{name}:{line}: invalid {k}')
                            rows.append(row)
                        nodes, relationships = session.execute_write(write_batch, query, rows)
                        created_nodes += nodes
                        created_relationships += relationships
                        count += len(rows)
                        if count % 250000 == 0:
                            print(f'{name}: {count:,} rows processed', flush=True)
                entry = {'file': name, 'rows_processed': count, 'nodes_created': created_nodes,
                         'relationships_created': created_relationships}
                report['files'].append(entry)
                print(json.dumps(entry), flush=True)
            report['counts_after'] = statistics(session)


    report['elapsed_seconds'] = round(time.monotonic() - started, 2)
    report['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()
