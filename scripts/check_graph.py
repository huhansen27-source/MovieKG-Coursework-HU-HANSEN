"""Audit the Task 1 graph against the source CSVs using complete set comparisons."""


import csv, hashlib, itertools, json, sqlite3, tempfile
from datetime import datetime, timezone
from pathlib import Path
from neo4j import GraphDatabase
from graph_io import ROOT, parser, password, statistics


def clean(v):
    return None if v in (None, '', '\\N') else v


def number(v):
    return None if clean(v) is None else int(float(v))


def encode(row):
    return json.dumps(list(row), ensure_ascii=False, separators=(',', ':'))


def main():
    p = parser(__doc__)
    p.add_argument('--source-dir', type=Path, default=ROOT)
    p.add_argument('--output-dir', type=Path, default=ROOT/'outputs/task1/checks')
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    report = dict(checked_at_utc=datetime.now(timezone.utc).isoformat(), database=args.database,
                  read_only=True, source_files={}, checks={}, reconciliation={})


    source_ids = {}
    for kind,filename,key in [('Movie','movies_nodes.csv','tconst'),('Person','persons_nodes.csv','nconst')]:
        with (args.source_dir/filename).open(encoding='utf-8-sig',newline='') as f:
            source_ids[kind] = {r[key] for r in csv.DictReader(f)}
    orphan_keys = set()
    orphan_rows = []
    with (args.source_dir/'movie_person_edges.csv').open(encoding='utf-8-sig',newline='') as f:
        for record,r in enumerate(csv.DictReader(f),2):
            person,movie,role = r['nconst'],r['tconst'],r.get('role',r.get('category'))
            if person not in source_ids['Person'] or movie not in source_ids['Movie']:
                orphan_keys.add((person,movie,role))
                orphan_rows.append(dict(source_record=record,person_id=person,movie_id=movie,role=role,
                    missing_person=person not in source_ids['Person'],missing_movie=movie not in source_ids['Movie']))
    report['source_endpoint_check'] = dict(rows_with_absent_endpoints=len(orphan_rows),
        distinct_relationship_keys=len(orphan_keys),missing_person_rows=sum(r['missing_person'] for r in orphan_rows),
        missing_movie_rows=sum(r['missing_movie'] for r in orphan_rows))
    with (args.output_dir/'source_edges_missing_endpoints.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['source_record','person_id','movie_id','role','missing_person','missing_movie'])
        w.writeheader();w.writerows(orphan_rows)
    report['checks']['source_endpoints_complete'] = not orphan_rows


    specs = {
        'Movie': ('movies_nodes.csv', lambda r: (clean(r['tconst']), clean(r.get('title',r.get('primaryTitle'))), number(r.get('year',r.get('startYear'))), clean(r['genres'])),
                  'MATCH (m:Movie) RETURN m.tconst,m.title,m.year,m.genres'),
        'Person': ('persons_nodes.csv', lambda r: (clean(r['nconst']), clean(r.get('name',r.get('primaryName'))), number(r['birthYear'])),
                   'MATCH (p:Person) RETURN p.nconst,p.name,p.birthYear'),
        'PARTICIPATED_IN': ('movie_person_edges.csv', lambda r: (clean(r['nconst']),clean(r['tconst']),clean(r.get('role',r.get('category')))),
                           'MATCH (p:Person)-[r:PARTICIPATED_IN]->(m:Movie) RETURN p.nconst,m.tconst,r.role')}


    with tempfile.TemporaryDirectory(prefix='moviekg_check_') as temp:
        db = sqlite3.connect(str(Path(temp)/'audit.sqlite'))
        db.execute('PRAGMA journal_mode=OFF')
        db.execute('PRAGMA synchronous=OFF')
        try:
            with GraphDatabase.driver(args.uri, auth=(args.user,password())) as driver:
                driver.verify_connectivity()
                with driver.session(database=args.database,fetch_size=5000) as s:
                    report['counts_before'] = statistics(s)
                    for kind,(filename,normalize,query) in specs.items():
                        print('Comparing',kind,flush=True)
                        db.execute('CREATE TABLE source (key TEXT,value TEXT PRIMARY KEY)')
                        db.execute('CREATE TABLE graph (value TEXT PRIMARY KEY)')
                        total = missing = 0
                        path = args.source_dir/filename
                        with path.open(encoding='utf-8-sig',newline='') as f:
                            reader = csv.DictReader(f)
                            while batch := list(itertools.islice(reader,5000)):
                                values = [normalize(r) for r in batch]
                                total += len(values)
                                missing += sum(any(x is None for x in v[:3 if kind=='PARTICIPATED_IN' else 2]) for v in values)
                                db.executemany('INSERT OR IGNORE INTO source VALUES (?,?)',
                                    [(encode(v if kind=='PARTICIPATED_IN' else [v[0]]),encode(v)) for v in values])
                        db.commit()
                        keys = db.execute('SELECT count(DISTINCT key) FROM source').fetchone()[0]
                        distinct = db.execute('SELECT count(*) FROM source').fetchone()[0]
                        graph_rows = 0
                        result = s.run(query)
                        while batch := list(itertools.islice(result,5000)):
                            graph_rows += len(batch)
                            db.executemany('INSERT OR IGNORE INTO graph VALUES (?)',[(encode(r),) for r in batch])
                        db.commit()
                        differences = {}
                        for name,sql in [('source_only','SELECT value FROM source EXCEPT SELECT value FROM graph'),
                                         ('graph_only','SELECT value FROM graph EXCEPT SELECT value FROM source')]:
                            differences[name+'_count'] = db.execute('SELECT count(*) FROM ('+sql+')').fetchone()[0]
                            differences[name+'_sample'] = [json.loads(r[0]) for r in db.execute(sql+' LIMIT 10')]
                        digest = hashlib.sha256()
                        with path.open('rb') as f:
                            for block in iter(lambda:f.read(1048576),b''):
                                digest.update(block)
                        expected = keys-len(orphan_keys) if kind=='PARTICIPATED_IN' else keys
                        expected_omissions = len(orphan_keys) if kind=='PARTICIPATED_IN' else 0
                        only_expected_omissions = differences['source_only_count']==expected_omissions
                        if kind=='PARTICIPATED_IN':
                            only_expected_omissions = only_expected_omissions and all(
                                tuple(json.loads(r[0])) in orphan_keys for r in db.execute(
                                    'SELECT value FROM source EXCEPT SELECT value FROM graph'))
                        okay = graph_rows==expected and only_expected_omissions and differences['graph_only_count']==0
                        report['source_files'][kind] = dict(file=str(path.resolve()),sha256=digest.hexdigest(),
                            rows=total,distinct_records=distinct,distinct_import_keys=keys,rows_with_missing_required_fields=missing)
                        report['reconciliation'][kind] = dict(source_rows=total,expected_merge_count=expected,
                            actual_graph_rows=graph_rows,graph_minus_expected=graph_rows-expected,
                            source_rows_beyond_distinct_keys=total-keys,**differences,
                            explanation=(('Distinct source records match graph records; missing optional/required values are checked separately.' if kind!='PARTICIPATED_IN' else
                            'CSV rows minus repeated (person,movie,role) keys minus distinct keys with absent source endpoints exactly equal graph edges. Source-only records are precisely the absent-endpoint keys.') if okay else
                            'Inspect repeated keys, missing fields and mismatch samples. MERGE collapses repeated keys; absent endpoints prevent edge import; changed properties also cause record differences.'))
                        report['checks'][kind+'_source_reconciliation'] = okay
                        db.execute('DROP TABLE source')
                        db.execute('DROP TABLE graph')


                    queries = {
                        'duplicate_movie_id_groups':'MATCH (m:Movie) WHERE m.tconst IS NOT NULL WITH m.tconst AS id,count(*) AS n WHERE n>1 RETURN count(*) AS n',
                        'duplicate_person_id_groups':'MATCH (p:Person) WHERE p.nconst IS NOT NULL WITH p.nconst AS id,count(*) AS n WHERE n>1 RETURN count(*) AS n',
                        'movies_missing_id_or_title':'MATCH (m:Movie) WHERE m.tconst IS NULL OR trim(m.tconst) IN $missing OR m.title IS NULL OR trim(m.title) IN $missing RETURN count(*) AS n',
                        'persons_missing_id_or_name':'MATCH (p:Person) WHERE p.nconst IS NULL OR trim(p.nconst) IN $missing OR p.name IS NULL OR trim(p.name) IN $missing RETURN count(*) AS n',
                        'invalid_participation_endpoints':'MATCH (a)-[r:PARTICIPATED_IN]->(b) WHERE NOT a:Person OR NOT b:Movie RETURN count(r) AS n',
                        'duplicate_participation_groups':'MATCH (p)-[r:PARTICIPATED_IN]->(m) WITH p,m,r.role AS role,count(*) AS n WHERE n>1 RETURN count(*) AS n',
                        'participation_missing_role':'MATCH ()-[r:PARTICIPATED_IN]->() WHERE r.role IS NULL OR trim(r.role) IN $missing RETURN count(r) AS n'}
                    report['missing_property_samples'] = {
                        'Movie': s.run('MATCH (m:Movie) WHERE m.title IS NULL OR trim(m.title) IN $missing RETURN m.tconst AS id,m.title AS title LIMIT 10',missing=['','\\N']).data(),
                        'Person': s.run('MATCH (p:Person) WHERE p.name IS NULL OR trim(p.name) IN $missing RETURN p.nconst AS id,p.name AS name LIMIT 10',missing=['','\\N']).data()}
                    report['violations'] = {k:s.run(q,missing=['','\\N']).single()['n'] for k,q in queries.items()}
                    report['checks'].update({k:v==0 for k,v in report['violations'].items()})
                    report['relationship_inventory'] = s.run('MATCH (a)-[r]->(b) RETURN type(r) AS type,labels(a) AS source_labels,labels(b) AS target_labels,count(*) AS count ORDER BY type').data()
                    report['constraints'] = s.run('SHOW CONSTRAINTS YIELD name,type,labelsOrTypes,properties RETURN name,type,labelsOrTypes,properties').data()
                    report['counts_after'] = statistics(s)
                    report['checks']['stable_counts'] = report['counts_before']==report['counts_after']
        finally:
            db.close()


    report['limitation'] = 'Run with graph writers stopped. Stable counts cannot rule out concurrent property edits. Sources are filtered project CSVs, not the unavailable full IMDb TSV snapshot.'
    report['passed'] = all(report['checks'].values())
    (args.output_dir/'graph_check.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    lines = ['# Task 1 Graph Audit','',f"Database: {args.database}. Read-only. Overall: {'PASS' if report['passed'] else 'FAIL'}.",'',
        '| Type | CSV rows | Importable distinct keys | Graph rows | Source-only | Graph-only |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for k,v in report['reconciliation'].items():
        lines.append(f"| {k} | {v['source_rows']} | {v['expected_merge_count']} | {v['actual_graph_rows']} | {v['source_only_count']} | {v['graph_only_count']} |")
    lines += ['','## Integrity checks','']+[f'- {k}: {v} violations.' for k,v in report['violations'].items()]
    lines += ['','## Count explanation','',
        'preprocess.py retains titleType=movie and startYear>=2020; selects principal credits for those movies; selects people referenced by those credits. These are filtered CSV counts, not full IMDb counts. People are not filtered by birth year.','']
    lines += [f"- {k}: {v['explanation']}" for k,v in report['reconciliation'].items()]
    lines += ['','## Source issues','',
        f"Source edge rows with absent endpoints: {len(orphan_rows)}; distinct keys: {len(orphan_keys)}. See source_edges_missing_endpoints.csv. These omissions are explained, not repaired.",
        'Missing titles/names remain null to preserve source fidelity. No facts are invented; required-field quality checks remain FAIL until a documented correction or explicit missing-value policy is adopted.',
        json.dumps(report['missing_property_samples'],ensure_ascii=False)]
    lines += ['','Unknown optional birth years are permitted. Duplicate participation means the same Person, Movie and role; different roles are valid. Neo4j cannot have relationships without physical endpoints; labels and direction are checked.','',report['limitation'],'','Full hashes, constraints and mismatch samples: graph_check.json.']
    (args.output_dir/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('GRAPH_CHECK',report['passed'],flush=True)
    if not report['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
