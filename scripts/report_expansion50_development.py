"""Replay automatic runs, preserve review queues and report development results honestly."""
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from graph_io import ROOT
from prepare_evaluation import check_frozen, OUT as EVALUATION
from validate_text_extraction_run import validate

OUT = ROOT / 'outputs/task2/expansion50/automatic_development_complete'


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def read(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip()]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def main():
    check_frozen()
    lock = load(EVALUATION / 'dataset_lock.json')
    predictions = load(EVALUATION / 'predictions_lock.json')
    assert sha(ROOT / lock['evaluation_file']) == lock['evaluation_sha256']
    assert sha(ROOT / 'data/raw/expanded/development_all.jsonl') == lock['development_sha256']
    assert sha(EVALUATION / 'freeze.json') == predictions['freeze_sha256']
    assert sha(EVALUATION / 'dataset_lock.json') == predictions['dataset_lock_sha256']
    for method in predictions['methods']:
        for filename, digest in method['artifact_hashes'].items():
            assert sha(ROOT / method['run_directory'] / filename) == digest
    available = load(ROOT / 'data/raw/expansion50/development/preparation_report.json')
    completed = load(ROOT / 'data/raw/expansion50/development/completion_report.json')
    assert completed['status'] == 'complete' and completed['complete_paragraphs'] == 90
    current_gaps = [{**m, 'additional_complete_paragraphs_needed': max(0, 3 - m['complete_paragraphs'])} for m in completed['inventory']]
    write_csv(ROOT / 'data/raw/expansion50/development/collection_gaps_latest.csv', current_gaps, list(current_gaps[0]))
    docs = read(ROOT / 'data/raw/expansion50/development/documents_complete.jsonl')
    docmap = {d['document_id']: d for d in docs}
    assert len(docs) == 96 and len({d['movie_id'] for d in docs}) == 30
    assert all(d['split'] == 'development' for d in docs)
    latest = load(OUT / 'latest_run.json')
    seed = read(ROOT / 'outputs/task2/expansion50/preparation/human_approved_facts.jsonl')
    positives = {(f['movie_id'], f['work_id']) for f in seed}
    reports = []
    queue = []
    no_candidates = []
    film_rows = []
    document_predictions = {d['document_id']: {} for d in docs}
    for summary in latest['results']:
        run = OUT / 'runs' / summary['run_id']
        verified = validate(run)
        evidence = read(run / 'evidence.jsonl')
        for d in docs:
            document_predictions[d['document_id']][summary['variant']] = [
                {k:e.get(k) for k in ['evidence_id','movie_mention','work_mention','movie_id','work_id','work_title','work_author','status','decision_reason','passage_text']}
                for e in evidence if e['document_id'] == d['document_id']]
        accepted = [e for e in evidence if e['status'] == 'accepted']
        pairs = {(e['movie_id'], e['work_id']) for e in accepted}
        reasons = dict(Counter(e['decision_reason'] for e in evidence if e['status'] != 'accepted'))
        reports.append(dict(**summary, replay_verification=verified, distinct_accepted_pairs=len(pairs),
                            positive_seed_pair_overlap=len(pairs & positives), positive_seed_pairs=13,
                            nonaccepted_reasons=reasons))
        detected = {e['document_id'] for e in evidence}
        for index, e in enumerate(evidence, 1):
            d = docmap[e['document_id']]
            queue.append(dict(review_item=summary['variant'] + '_' + str(index).zfill(3), variant=summary['variant'],
                              run_id=summary['run_id'], evidence_id=e['evidence_id'], document_id=e['document_id'],
                              article_movie_id=d['movie_id'], article_movie_title=d['movie_title'], movie_year=d['movie_year'],
                              movie_mention=e['movie_mention'], work_mention=e['work_mention'],
                              predicted_movie_id=e['movie_id'], predicted_work_id=e['work_id'],
                              predicted_work_title=e.get('work_title', ''), predicted_work_author=e.get('work_author', ''),
                              automatic_status=e['status'], decision_reason=e['decision_reason'],
                              evidence_text=e['passage_text'], complete_document_text=d['text'], source_revision_url=d['source_revision_url'],
                              content_scope=d['content_scope'], human_decision='Pending', reviewer='', review_date='', corrections='',
                              prior_positive_pair_overlap=(e['movie_id'], e['work_id']) in positives))
        for d in docs:
            if d['document_id'] not in detected:
                no_candidates.append(dict(variant=summary['variant'], document_id=d['document_id'], movie_id=d['movie_id'],
                                          movie_title=d['movie_title'], content_scope=d['content_scope'], complete_document_text=d['text'],
                                          source_revision_url=d['source_revision_url'], human_checked_complete_document='Pending',
                                          missed_mentions_or_relations='', reviewer='', review_date=''))
        for mid in sorted({d['movie_id'] for d in docs}):
            examples = [e for e in evidence if docmap[e['document_id']]['movie_id'] == mid]
            title = next(d['movie_title'] for d in docs if d['movie_id'] == mid)
            film_rows.append(dict(variant=summary['variant'], movie_id=mid, movie_title=title,
                                  raw_candidates=len(examples), accepted=sum(e['status'] == 'accepted' for e in examples),
                                  unresolved=sum(e['status'] == 'unresolved' for e in examples), rejected=sum(e['status'] == 'rejected' for e in examples)))
    write_csv(OUT / 'manual_candidate_review.csv', queue, list(queue[0]))
    write_csv(OUT / 'manual_no_candidate_review.csv', no_candidates, list(no_candidates[0]))
    write_csv(OUT / 'per_film_counts.csv', film_rows, list(film_rows[0]))
    document_review = [dict(review_number=i, document_id=d['document_id'], movie_id=d['movie_id'],
                            movie_title=d['movie_title'], movie_year=d['movie_year'], content_scope=d['content_scope'],
                            complete_document_text=d['text'], source_revision_url=d['source_revision_url'],
                            baseline_suggestions=json.dumps(document_predictions[d['document_id']]['baseline'],ensure_ascii=False),
                            improved_suggestions=json.dumps(document_predictions[d['document_id']]['improved'],ensure_ascii=False),
                            human_checked_complete_document='Pending', human_movie_mentions='', human_literary_mentions='',
                            human_literary_identities='', human_adaptation_facts_and_evidence='',
                            reviewer='', review_date='', notes='',
                            review_scope='Development system audit with visible predictions; not independent blind evaluation gold.')
                       for i,d in enumerate(docs,1)]
    write_csv(OUT / 'manual_document_review.csv', document_review, list(document_review[0]))
    record = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), status='automatic_development_runs_complete_not_final_evaluation',
                  development_films=30, complete_paragraphs=90, retained_excerpt_documents=6, total_documents=96,
                  newly_collected_paragraphs=completed['newly_collected_documents'], registry_works=available['registry_works'],
                  results=reports, precision_recall_f1=None, metrics_status='No exhaustive human development gold; candidate counts and seed overlap are not accuracy metrics.',
                  graph_import_performed=False, llm_calls=0, new_evaluation_texts_accessed=False,
                  original_frozen_inputs_and_predictions_unchanged=True,
                  sampling_caveats=completed['caveat'], body_links='Preserved for historical and newly collected original-film paragraphs; absent in reviewed-workbook text. No links reconstructed.',
                  inherited_runner_limitations_note='The unchanged historical runner emits a generic pilot-development-snippets label. This companion report records the actual 90 complete paragraphs and 6 excerpts; it does not reinterpret these as held-out data.')
    dump(OUT / 'verified_comparison.json', record)
    paths = ['data/raw/expansion50/development/documents_complete.jsonl',
             'data/processed/work_registry_expansion50_development_v1.jsonl',
             'scripts/text_extraction.py', 'scripts/run_text_extraction.py', 'outputs/task1/movies_nodes.csv']
    dump(OUT / 'development_dataset_lock.json', dict(created_at_utc=record['recorded_at_utc'],
            purpose='Development provenance checkpoint, not a declaration that a new final-evaluation method is frozen.',
            hashes={p:sha(ROOT / p) for p in paths}))
    lines = ['# Expanded automatic development extraction', '',
             'Student: HU HANSEN. This is a development experiment, separate from the graph import and independent held-out evaluation.', '',
             '## Corpus', '',
             'All 30 development films now have three complete saved body paragraphs (90 total). Six historical or supplementary excerpt documents are retained, giving 96 input documents. The missing 35 paragraphs were collected from the original films\' pinned Wikipedia revisions. Original text files and frozen evaluation artifacts were not edited. The 20 evaluation films remain excluded from these runs; no new evaluation prose was accessed.', '',
             'The combined 24-novel gazetteer uses development literary identities. Both variants use exactly the same documents, registry and Task 1 movie snapshot; only the cue vocabulary differs. The extractor remains version 1.0.2. This is a separate expanded-gazetteer development experiment, not a rerun of the old evaluation with an altered registry.', '',
             '## Results', '', '| Variant | Documents | Raw candidates | Accepted automatically | Rejected | Unresolved | Distinct accepted pairs |', '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for r in reports:
        lines.append(f"| {r['variant']} | 96 | {r['raw_candidates']} | {r['accepted']} | {r['rejected']} | {r['unresolved']} | {r['distinct_accepted_pairs']} |")
    lines += ['', 'Accepted means automatic guards passed; it does not mean a human approved the exact predicted spans or assertion in that document. Raw predictions are preserved. Both runs replay exactly, including evidence offsets, identities and accepted/rejected/unresolved partitions. No automatic output was imported into Neo4j.', '',
              'Positive seed pair overlap (out of the 13 previously approved new-film graph facts): ' + '; '.join(r['variant'] + '=' + str(r['positive_seed_pair_overlap']) for r in reports) + '. This is a diagnostic pair overlap, not recall or F1; the seed list is not exhaustive gold and does not validate every supporting prediction.', '',
              '## Review files', '',
              '- `outputs/task2/expansion50/automatic_development_complete/manual_document_review.csv`: one row per document (96 rows), both methods\' suggestions and blank complete-document review fields. This is an assisted development audit, not blind held-out gold.',
              '- `outputs/task2/expansion50/automatic_development_complete/manual_candidate_review.csv`: all predictions with full document context, automatic decisions and blank human review fields.',
              '- `outputs/task2/expansion50/automatic_development_complete/manual_no_candidate_review.csv`: no-candidate documents, retained so missed facts can be checked.',
              '- `outputs/task2/expansion50/automatic_development_complete/per_film_counts.csv`: film-level detector counts.',
              '- Run folders preserve exact code, rules, inputs, untouched candidates and all decision files. `verified_comparison.json` records replay validation and limits.', '',
              '## Limits and remaining work', '', completed['caveat'], '',
              'The reviewed workbook does not retain HTML links, so those passages receive no reconstructed links. This can leave same-name novel references unresolved. Rules may miss based upon, split initials into sentence fragments, or mistake early development projects for finished films. Unresolved records remain in the archive rather than being silently corrected.', '',
              'The old runner\'s generic pilot-snippets label is inherited boilerplate. The actual run scope is the 90 complete development paragraphs plus 6 retained excerpts described here.', '',
              'Exhaustive human development review, a justified new method and any planned LLM comparison remain to be completed. Freeze the final method/registry/settings before collecting and annotating the 10 newly reserved evaluation films. Report new evaluation separately from the previously seen original evaluation set. No independent precision/recall/F1 or LLM experiment is claimed by this step.']
    (ROOT / 'docs/expansion50_automatic_development.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({k:record[k] for k in ['status','development_films','complete_paragraphs','total_documents','newly_collected_paragraphs','registry_works']}, indent=2))
    print('Replay validation and original frozen artifact checks PASS.')


if __name__ == '__main__':
    main()
