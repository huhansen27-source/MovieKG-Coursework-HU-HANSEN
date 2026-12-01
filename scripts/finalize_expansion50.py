"""Archive integration inputs and write an evidence-linked report after a successful run."""
import csv
import hashlib
import json
import shutil
from pathlib import Path
from graph_io import ROOT
from prepare_evaluation import check_frozen, OUT as EVALUATION


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    latest = load(ROOT / 'outputs/task2/expansion50/latest_execution.json')
    assert latest['status'] == 'complete'
    run = ROOT / latest['run_directory']
    assert latest['repeated_created'] == dict(nodes_created=0, relationships_created=0)
    assert latest['independent_source_join_checks_passed'] and latest['structured_full_content_preserved']
    assert all(r['unchanged'] for r in latest['fixed_questions'])
    check_frozen()
    lock = load(EVALUATION / 'dataset_lock.json')
    predictions = load(EVALUATION / 'predictions_lock.json')
    assert digest(ROOT / lock['evaluation_file']) == lock['evaluation_sha256']
    assert digest(ROOT / 'data/raw/expanded/development_all.jsonl') == lock['development_sha256']
    assert digest(EVALUATION / 'freeze.json') == predictions['freeze_sha256']
    assert digest(EVALUATION / 'dataset_lock.json') == predictions['dataset_lock_sha256']
    n = 0
    for method in predictions['methods']:
        for filename, sha in method['artifact_hashes'].items():
            assert digest(ROOT / method['run_directory'] / filename) == sha
            n += 1
    paths = [
        'data/processed/corpus_manifest_50.csv',
        'data/processed/work_registry_expansion50_reviewed_v1.jsonl',
        'data/raw/expansion50/reviewed_passages.jsonl',
        'data/raw/expansion50/reviewed_sources.jsonl',
        'outputs/task2/expansion50/preparation/human_approved_facts.jsonl',
        'outputs/task2/expansion50/preparation/preparation_report.json',
        'scripts/integrate_expansion50.py',
        'queries/q4_corpus_literary_adaptations.cypher',
        'queries/q5_corpus_shared_novels.cypher',
    ]
    record = dict(frozen_input_and_prediction_checks_passed=True, locked_prediction_artifacts_verified=n,
                  archive_timing='Copied after successful integration; integration inputs were not edited during execution.', files={})
    for name in paths:
        source, dest = ROOT / name, run / 'inputs' / name
        if dest.exists():
            assert digest(dest) == digest(source), 'Archived input differs; do not overwrite.'
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        record['files'][name] = digest(dest)
    (run / 'input_archive_manifest.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    before = load(run / 'before/results.json')
    after = load(run / 'after/results.json')
    lines = ['# Verified 50-film development-fact integration', '',
             'Student: HU HANSEN. Execution: ' + latest['run_id'] + '. Database: ' + latest['database'] + '.', '',
             'The formal corpus manifest has 50 films: 30 development and 20 evaluation. This run imports 13 human-approved development adaptation facts about 12 novel identities; it does not complete the expanded evaluation.', '',
             '## Graph counts', '', '| Element | Before | After |', '| --- | ---: | ---: |']
    for name in latest['before_counts']:
        lines.append(f"| {name} | {latest['before_counts'][name]:,} | {latest['after_counts'][name]:,} |")
    lines += ['', 'The first import created 12 Work nodes and 13 BASED_ON relationships. A repeat import created zero nodes and zero relationships. Movie, Person and PARTICIPATED_IN contents match every original snapshot record before and after.', '',
              '## Original five fixed queries', '', '| Question | Before rows | After rows |', '| --- | ---: | ---: |']
    for r in latest['fixed_questions']:
        lines.append(f"| {r['question']} | {r['before_rows']} | {r['after_rows']} |")
    lines += ['', 'These before counts describe the previously enriched graph, not an empty Task 1 graph. The fixed Q4 still selects Denis Villeneuve and the fixed Q5 still selects Dune; their unchanged answers are expected.', '',
              '## Supplementary corpus-wide queries', '', '| Query | Before rows | After rows |', '| --- | ---: | ---: |']
    for r in latest['expanded_questions']:
        lines.append(f"| {r['question']} | {r['before_rows']} | {r['after_rows']} |")
    b4, a4 = before['Q4_all_corpus_directors'], after['Q4_all_corpus_directors']
    lines += ['', f"Q4 returns director/movie/novel paths, not unique movies. Distinct supported films increase from {len({r['movie_id'] for r in b4})} to {len({r['movie_id'] for r in a4})}. Multiple directors can produce several rows for a film.", '',
              'For example, Guillermo del Toro has supported paths through Pinocchio to The Adventures of Pinocchio, and through Frankenstein to Frankenstein. Director credits come from IMDb; adaptation facts come from the reviewed text.', '', 'Q5 now returns these unordered pairs:', '']
    for r in after['Q5_all_corpus_shared_works']:
        lines.append(f"- {r['first_movie']} + {r['second_movie']} -> {r['work_title']} ({r['author']}).")
    lines += ['', 'Each Q5 result retains the principal staff for both movies. Independent joins against the source credit CSV validate the Q4 paths and Q5 staff; shared-work evidence validates the Q5 pairs.', '',
              '## Provenance and verification', '',
              'The graph retains evidence passage IDs, source text/URLs/hashes/attribution, human reviewer and review date, method, development split and import run ID for each new relation. The reviewed novel identities use title, author, year and saved source context; a title alone is not a merge key.', '',
              'The method is AI-assisted drafting followed by human-confirmed development curation. These facts are not presented as predictions from the frozen extractors, and they do not measure held-out accuracy.', '',
              f'Original frozen inputs, methods and {n} locked prediction artifacts pass verification after integration. No new evaluation prose was collected or imported.', '',
              'Execution artifacts: `' + latest['run_directory'] + '/` (before/after CSV and JSON, graph snapshots, import receipt, full structured-content checks, comparison.json and archived inputs).', '',
              '## Remaining work', '',
              'The 50-film expansion still requires completion of its text corpus, separate automatic extraction runs, any planned LLM comparison, additional human annotation, independent new evaluation, and a clean empty-database rebuild of the extension. Historical 25-film metrics remain unchanged.', '',
              'The earlier attempt was blocked by automatic approval review of an unexpected telemetry request. After the user configured the documented PowerShell opt-out and restarted the execution application, the new process inherited the opt-out and this run completed. This does not establish that PowerShell was the exclusive cause of the earlier request.']
    report = ROOT / 'docs/expansion50_integration_results.md'
    report.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (run / 'comparison.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('FINALIZED', latest['run_directory'], 'frozen_prediction_artifacts_verified', n)


if __name__ == '__main__':
    main()
