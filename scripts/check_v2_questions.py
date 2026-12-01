"""Read-only check of the formal and expanded Task 2 questions after the v2 import."""
import argparse
import csv
import itertools
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from neo4j import GraphDatabase

from import_contract_v2 import OUT, ROOT, URI
from integrate_expansion50 import credentials, dump
from local_graph_network import install


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def snapshot_pairs(snap, in_scope):
    kinds = {w['properties']['work_id']: w['properties']['kind'] for w in snap['works']}
    return {(r['movie_id'], r['work_id']) for r in snap['relations']
            if r['movie_id'] in in_scope and kinds[r['work_id']] in ('novel', 'poem')
            and r['properties'].get('status') == 'accepted' and r['properties'].get('evidence_id')}


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('import_run', type=Path)
    args = p.parse_args()
    before = load(args.import_run / 'before_graph.json')
    after = load(args.import_run / 'after_graph.json')
    ids = {m['movie_id'] for m in read_csv(ROOT / 'data/processed/corpus_manifest_50.csv')}
    assert len(ids) == 50
    in_scope = {m['tconst'] for m in read_csv(ROOT / 'outputs/task1/movies_nodes.csv')
                if m['tconst'] in ids and m['year'] and 2020 <= int(float(m['year'])) <= 2025}
    old_pairs = snapshot_pairs(before, in_scope)
    new_pairs = snapshot_pairs(after, in_scope)
    assert old_pairs <= new_pairs
    staff = defaultdict(set)
    for r in read_csv(ROOT / 'movie_person_edges.csv'):
        if r['tconst'] in in_scope:
            staff[r['tconst']].add((r['nconst'], r['category']))

    def q4(pairs):
        return {(p, m, w) for m, w in pairs for p, role in staff[m] if role == 'director'}

    def q5(pairs):
        works = defaultdict(set)
        for m, w in pairs:
            works[w].add(m)
        return {(a, b, w) for w, movies in works.items()
                for a, b in itertools.combinations(sorted(movies), 2)}

    queries = {
        'formal_q4': 'q4_villeneuve_literary_adaptations.cypher',
        'formal_q5': 'q5_dune_shared_novel.cypher',
        'corpus_q4': 'q4_corpus_literary_works.cypher',
        'corpus_q5': 'q5_corpus_shared_literary_works.cypher',
    }
    install(URI)
    with GraphDatabase.driver(URI, auth=credentials(), telemetry_disabled=True) as d:
        with d.session(database='neo4j') as s:
            def read_queries(tx):
                result = {}
                for key, name in queries.items():
                    c = tx.run((ROOT / 'queries' / name).read_text(encoding='utf-8'),
                               **({'movie_ids': sorted(ids)} if key.startswith('corpus') else {}))
                    result[key] = (list(c.keys()), c.data())
                return result
            result = s.execute_read(read_queries)

    historical = load(ROOT / 'outputs/task2/enrichment/execution/after/question_results.json')['results']
    for key in ('formal_q4', 'formal_q5'):
        assert result[key][1] == historical[key.removeprefix('formal_').upper()]
    actual4 = {(r['director_id'], r['movie_id'], r['work_id']) for r in result['corpus_q4'][1]}
    actual5 = {(r['first_movie_id'], r['second_movie_id'], r['work_id']) for r in result['corpus_q5'][1]}
    assert actual4 == q4(new_pairs) and actual5 == q5(new_pairs)
    assert len(actual4) == len(result['corpus_q4'][1]) and len(actual5) == len(result['corpus_q5'][1])
    for r in result['corpus_q5'][1]:
        for side in ('first', 'second'):
            assert {(p['person_id'], p['role']) for p in r[side + '_movie_staff']} == staff[r[side + '_movie_id']]
    q4_added = [r for r in result['corpus_q4'][1] if (r['movie_id'], r['work_id']) not in old_pairs]
    assert len(q4_added) == len(actual4 - q4(old_pairs))
    out = OUT / 'query_checks' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out.mkdir(parents=True, exist_ok=False)
    for key, (fields, rows) in result.items():
        with (out / f'{key}.csv').open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v
                                 for k, v in row.items()})
    report = dict(import_run=args.import_run.resolve().relative_to(ROOT).as_posix(),
                  formal_q4=len(result['formal_q4'][1]), formal_q5=len(result['formal_q5'][1]),
                  corpus_q4_before=len(q4(old_pairs)), corpus_q4_after=len(actual4), corpus_q4_added=q4_added,
                  corpus_q5_before=len(q5(old_pairs)), corpus_q5_after=len(actual5),
                  corpus_q5_pairs=result['corpus_q5'][1], formal_answers_match_saved=True,
                  checked_against_snapshot_and_source_credits=True)
    dump(out / 'comparison.json', report)
    print(json.dumps({k: v for k, v in report.items() if k != 'corpus_q5_pairs'}, ensure_ascii=True))
    print(out)


if __name__ == '__main__':
    main()
