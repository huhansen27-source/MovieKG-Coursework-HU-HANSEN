"""Explain fresh evaluation errors without changing predictions or reference labels."""
import argparse
import csv
from collections import Counter
from pathlib import Path

from run_fresh_evaluation import OUT, dataset, digest, load, read, validate_gold, write


def relations(row):
    entities = {e['entity_id']: e for e in row['entities']}
    for relation in row['relations']:
        head, tail = (entities[relation[k]] for k in ('head', 'tail'))
        key = (relation['type'], head['start'], head['end'], tail['start'], tail['end'])
        yield key, head, tail


def analyze(run):
    _, documents = dataset()
    doc = {d['document_id']: d for d in documents}
    lock = load(OUT / 'predictions_lock.json')
    assert digest(OUT / 'dataset_lock.json') == lock['dataset_lock_sha256']
    metrics = load(run / 'metrics.json')
    gold_path = run / 'reference_gold.jsonl'
    assert digest(gold_path) == metrics['human_reference_sha256']
    assert digest(OUT / 'predictions_lock.json') == metrics['prediction_lock_sha256']
    gold = {r['document_id']: r for r in read(gold_path)}
    assert set(gold) == set(doc)
    for did, g in gold.items():
        validate_gold(g, doc[did])
    registries = {}
    for name in ('baseline_registry.jsonl', 'context_registry.jsonl'):
        registries[name] = {row['work_id'] for row in read(OUT / name)}
    expected_works = {tail['canonical_id'] for g in gold.values() for _, _, tail in relations(g)}
    summary = {}
    details = []
    for method, filename in lock['prediction_paths'].items():
        assert digest(OUT / filename) == lock['files'][filename]
        predicted = read(OUT / filename)
        assert len(predicted) == len(doc) and {r['document_id'] for r in predicted} == set(doc)
        totals = Counter(dict.fromkeys((
            'predicted_relations', 'missing_movie_id', 'missing_work_id', 'both_ids_present',
            'exact_text_matches', 'exact_text_matches_missing_work_id',
            'exact_text_matches_missing_movie_id'), 0))
        for row in predicted:
            did = row['document_id']
            reference = {key: (head, tail) for key, head, tail in relations(gold[did])}
            seen = set()
            for key, head, tail in relations(row):
                assert key not in seen
                seen.add(key)
                flags = bool(head.get('canonical_id')), bool(tail.get('canonical_id'))
                totals['predicted_relations'] += 1
                totals['missing_movie_id'] += not flags[0]
                totals['missing_work_id'] += not flags[1]
                totals['both_ids_present'] += all(flags)
                match = reference.get(key)
                totals['exact_text_matches'] += match is not None
                totals['exact_text_matches_missing_work_id'] += match is not None and not flags[1]
                totals['exact_text_matches_missing_movie_id'] += match is not None and not flags[0]
                details.append(dict(method=method, film=doc[did]['movie_title'], document_id=did,
                                    predicted_movie=head['text'], predicted_work=tail['text'],
                                    movie_id=head.get('canonical_id'), work_id=tail.get('canonical_id'),
                                    exact_text_match=match is not None,
                                    reference_work_id=match[1]['canonical_id'] if match else None))
        scores = metrics['results'][method]['metrics']
        assert totals['predicted_relations'] == scores['text_relations']['tp'] + scores['text_relations']['fp']
        assert totals['exact_text_matches'] == scores['text_relations']['tp']
        assert totals['both_ids_present'] == scores['relations']['tp'] + scores['relations']['fp']
        summary[method] = dict(totals)
    write(run / 'grounding_diagnostics.json', dict(
        methods=summary, reference_work_ids=sorted(expected_works),
        reference_work_ids_present_by_registry={k: sorted(v & expected_works) for k, v in registries.items()},
        prediction_lock_sha256=metrics['prediction_lock_sha256'], gold_sha256=metrics['human_reference_sha256']))
    with (run / 'grounding_diagnostics.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('run', type=Path)
    print(analyze(p.parse_args().run))
