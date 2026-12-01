"""Verify an empty-database rebuild against the baseline CSV contents and import report."""
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from neo4j import GraphDatabase
from graph_io import ROOT, parser, password, statistics
from export_task1 import JOBS, sha256


def normalized(values, fields):
    result = []
    for value, field in zip(values, fields):
        if value in ('', '\\N'):
            value = None
        if value is not None and field in ('year', 'birthYear'):
            value = int(float(value))
        result.append(value)
    return result


def update(digest, values, fields):
    text = json.dumps(normalized(values, fields), ensure_ascii=False, separators=(',', ':'))
    digest.update((text + '\n').encode('utf-8'))


def main():
    p = parser(__doc__)
    p.add_argument('--baseline-dir', type=Path, default=ROOT / 'outputs' / 'task1')
    p.add_argument('--import-report', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    args = p.parse_args()
    manifest = json.loads((args.baseline_dir / 'baseline_manifest.json').read_text(encoding='utf-8'))
    imported = json.loads(args.import_report.read_text(encoding='utf-8'))
    expected = manifest['counts']
    entries = {entry['file']: entry for entry in manifest['files']}
    report = {'database': args.database, 'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'expected_counts': expected, 'checks': []}
    report['started_empty'] = imported['counts_before'] == {k: 0 for k in expected}
    report['import_counts_match'] = imported['counts_after'] == expected
    report['creation_counters_match'] = (
        sum(x['nodes_created'] for x in imported['files']) == expected['Movie'] + expected['Person']
        and sum(x['relationships_created'] for x in imported['files']) == expected['PARTICIPATED_IN'])
    with GraphDatabase.driver(args.uri, auth=(args.user, password())) as driver:
        with driver.session(database=args.database, fetch_size=10000) as session:
            report['actual_counts'] = statistics(session)
            report['constraints'] = session.run(
                'SHOW CONSTRAINTS YIELD name,type,labelsOrTypes,properties '
                'RETURN name,type,labelsOrTypes,properties ORDER BY name').data()
            report['unique_imdb_constraints_present'] = all(
                any(c['type'] in ('UNIQUENESS', 'NODE_PROPERTY_UNIQUENESS') and c['labelsOrTypes'] == [label]
                    and c['properties'] == [prop] for c in report['constraints'])
                for label, prop in [('Movie', 'tconst'), ('Person', 'nconst')])
            for kind, name, fields, query in JOBS:
                path = args.baseline_dir / name
                csv_hash = hashlib.sha256()
                graph_hash = hashlib.sha256()
                csv_rows = graph_rows = 0
                with path.open(encoding='utf-8-sig', newline='') as stream:
                    for row in csv.DictReader(stream):
                        update(csv_hash, [row[field] for field in fields], fields)
                        csv_rows += 1
                for record in session.run(query):
                    update(graph_hash, [record[field] for field in fields], fields)
                    graph_rows += 1
                check = {'file': name, 'type': kind, 'csv_rows': csv_rows, 'graph_rows': graph_rows,
                         'source_checksum_matches': sha256(path) == entries[name]['sha256'],
                         'csv_content_sha256': csv_hash.hexdigest(),
                         'graph_content_sha256': graph_hash.hexdigest(),
                         'content_matches': csv_hash.digest() == graph_hash.digest(),
                         'counts_match': csv_rows == graph_rows == expected[kind]}
                report['checks'].append(check)
                print(f'{name}: content_matches={check["content_matches"]}, rows={graph_rows:,}', flush=True)
            report['sample_query'] = session.run(
                'MATCH (p:Person)-[r:PARTICIPATED_IN]->(m:Movie) WHERE m.title=$title '
                'RETURN m.tconst AS movie_id,m.title AS title,p.nconst AS person_id,'
                'p.name AS person,r.role AS role ORDER BY person_id,role LIMIT 5',
                title='Dune: Part One').data()
            total = session.run('MATCH (n) RETURN count(n) AS n').single()['n']
            total_rel = session.run('MATCH ()-[r]->() RETURN count(r) AS n').single()['n']
            report['no_extra_nodes_or_relationships'] = (
                total == expected['Movie'] + expected['Person']
                and total_rel == expected['PARTICIPATED_IN'])
    report['passed'] = all([
        report['started_empty'], report['import_counts_match'], report['creation_counters_match'],
        report['actual_counts'] == expected, report['unique_imdb_constraints_present'],
        report['no_extra_nodes_or_relationships'], bool(report['sample_query']),
        all(c['content_matches'] and c['source_checksum_matches'] and c['counts_match']
            for c in report['checks']),
    ])
    report['comparison_rules'] = 'Compare every exported property and directed relationship in sorted order; '
    report['comparison_rules'] += 'blank optional CSV values and missing properties are equivalent; years are integers.'
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print('REBUILD_VERIFICATION_PASSED' if report['passed'] else 'REBUILD_VERIFICATION_FAILED', flush=True)
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

