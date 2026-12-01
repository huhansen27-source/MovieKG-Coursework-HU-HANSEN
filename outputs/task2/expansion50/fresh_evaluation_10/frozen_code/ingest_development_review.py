"""Validate a human development audit without altering raw predictions or evaluation gold."""
import csv
import hashlib
import io
import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from graph_io import ROOT
from prepare_evaluation import check_frozen

SOURCE = ROOT / 'data/annotations/expansion50/library_reads/reviewed28_read.json'
OUT = ROOT / 'outputs/task2/expansion50/human_review_28'


def read(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip()]


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def lines(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in values), encoding='utf-8')


def normalized(value):
    return ' '.join(value.casefold().split())


def revision(url):
    match = re.search(r'[?&]oldid=(\d+)', url)
    return match.group(1) if match else url


def prepare():
    check_frozen()
    payload = load(SOURCE)['structuredContent']
    payload = payload.get('structuredContent', payload)
    file = payload['results'][0]
    assert not file['has_more']
    assert file['library_file_id'] == 'libfile_57964ef319248191bf0bd3560a17c938'
    rows = list(csv.DictReader(io.StringIO('\n'.join(file['content']))))
    assert len(rows) == len({r['evidence_id'] for r in rows}) == 28
    original = ROOT / 'outputs/task2/expansion50/automatic_development_complete'
    latest = load(original / 'latest_run.json')
    run_id = next(r['run_id'] for r in latest['results'] if r['variant'] == 'improved')
    run = original / 'runs' / run_id
    from validate_text_extraction_run import validate
    replay = validate(run)
    predictions = {r['evidence_id']:r for r in read(run / 'evidence.jsonl') if r['status'] == 'unresolved'}
    assert set(predictions) == {r['evidence_id'] for r in rows}
    docs = {d['document_id']:d for d in read(run / 'input_documents.jsonl')}
    registry = read(run / 'input_work_registry.jsonl')
    # Explicit, source-supported variants only; never discard initials or merge by title globally.
    title_variants = {'Frankenstein; or, The Modern Prometheus':'Frankenstein'}
    author_variants = {('The Cabin at the End of the World','Paul Tremblay'):'Paul G. Tremblay'}
    with (ROOT / 'data/processed/corpus_manifest_50.csv').open(encoding='utf-8-sig', newline='') as f:
        movies = {r['movie_id']:r for r in csv.DictReader(f)}
    overlay, accepted, excluded = [], [], []
    for row in rows:
        p = predictions[row['evidence_id']]
        d = docs[row['document_id']]
        assert row['run_id'] == run_id and row['variant'] == 'improved'
        assert row['complete_document_text'] == d['text']
        assert hashlib.sha256(d['text'].encode()).hexdigest() == d['text_sha256']
        assert row['article_movie_id'] == d['movie_id'] == row['human_movie_id']
        assert row['article_movie_title'] == d['movie_title'] and int(row['movie_year']) == d['movie_year']
        assert row['source_revision_url'] == d['source_revision_url']
        assert movies[d['movie_id']]['split'] == d['split'] == 'development'
        for field in ['movie_mention','work_mention','decision_reason','evidence_id']:
            assert row[field] == str(p[field]), 'Original prediction changed: ' + row['review_item'] + ':' + field
        assert row['evidence_text'] == p['passage_text']
        assert row['reviewer'] == 'HU HANSEN'
        date.fromisoformat(row['review_date'])
        contexts = [d]
        for c in json.loads(row['related_article_context_documents_json']):
            actual = docs[c['document_id']]
            assert actual['text'] == c['text'] and actual['source_revision_url'] == c['source_revision_url']
            assert actual['movie_id'] == d['movie_id']
            assert revision(actual['source_revision_url']) == revision(d['source_revision_url'])
            contexts.append(actual)
        quote = row['human_supporting_quote']
        assert quote and row['human_identity_basis']
        matches = [c for c in contexts if quote in c['text']]
        assert matches, 'Human quote not found in saved contexts: ' + row['review_item']
        support = [dict(document_id=c['document_id'], source_revision_url=c['source_revision_url'],
                        source_url=c['source_url'], text_sha256=c['text_sha256'],
                        quote=quote, start=c['text'].index(quote), end=c['text'].index(quote)+len(quote),
                        role='current_passage' if c['document_id']==d['document_id'] else 'same_article_context') for c in matches]
        decision = row['human_decision']
        assert decision in ('Accept','Reject','Unresolved')
        assert row['human_relation_supported'] in ('yes','no','uncertain')
        if decision == 'Accept':
            assert row['human_relation_supported'] == 'yes' and row['human_work_type'].startswith('小说')
        if decision == 'Unresolved':
            assert row['human_relation_supported'] == 'uncertain'
        title = title_variants.get(row['human_work_title'], row['human_work_title'])
        author = author_variants.get((title,row['human_work_author']),row['human_work_author'])
        work_matches = [w for w in registry if normalized(title) in [normalized(w['title'])]+[normalized(a) for a in w.get('aliases',[])] and normalized(author)==normalized(w['author'])]
        assert len(work_matches) <= 1
        if decision == 'Accept':
            assert len(work_matches) == 1, 'Accepted novel lacks unique curated identity.'
        work = work_matches[0] if work_matches else None
        human_year = int(row['human_work_year']) if row['human_work_year'] else None
        if work and human_year and work.get('publication_year'):
            assert human_year == work['publication_year']
        rid = 'human-review:sha256:' + hashlib.sha256(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        record = dict(review_id=rid, original_evidence_id=p['evidence_id'], original_run_id=run_id,
                      review_item=row['review_item'], document_id=d['document_id'], movie_id=d['movie_id'],
                      movie_title=d['movie_title'], movie_year=d['movie_year'], split='development',
                      decision=decision, relation_supported=row['human_relation_supported'],
                      work_candidate=dict(title=row['human_work_title'],author=row['human_work_author'],
                                          type=row['human_work_type'],year=human_year,matched_work_id=work['work_id'] if work else None),
                      work=work, reviewer=row['reviewer'], review_date=row['review_date'],
                      supporting_quote_locations=support, checked_context_document_ids=[c['document_id'] for c in contexts],
                      identity_basis=row['human_identity_basis'], corrections=row['corrections'],
                      raw_passage_text=p['passage_text'], current_document_text=d['text'],
                      source_revision_url=d['source_revision_url'], source_url=d['source_url'],
                      source_library_file_id=file['library_file_id'],
                      method='human_review_of_development_rule_unresolved_with_saved_context',
                      ready_for_graph_import=decision=='Accept')
        overlay.append(record)
        (accepted if decision=='Accept' else excluded).append(record)
    counts = dict(Counter(r['decision'] for r in overlay))
    assert counts == {'Accept':24,'Reject':1,'Unresolved':3}
    assert len({(r['movie_id'],r['work']['work_id']) for r in accepted}) == 17
    assert all(r['work_candidate']['title'] and r['work_candidate']['author'] for r in excluded if r['decision']=='Unresolved')
    OUT.mkdir(parents=True,exist_ok=True)
    # Normalized derivative of Library parsed text, not an assertion of original uploaded byte identity.
    csv_path = ROOT / 'data/annotations/expansion50/reviewed28_normalized.csv'
    with csv_path.open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    lines(OUT / 'human_review_overlay.jsonl',overlay)
    lines(OUT / 'accepted_evidence.jsonl',accepted)
    lines(OUT / 'excluded_and_unresolved.jsonl',excluded)
    pairs = sorted({(r['movie_id'],r['work']['work_id']) for r in accepted})
    write(OUT / 'accepted_pairs.json',[dict(movie_id=m,work_id=w,review_ids=[r['review_id'] for r in accepted if (r['movie_id'],r['work']['work_id'])==(m,w)]) for m,w in pairs])
    report = dict(status='human_review_validated',prepared_at_utc=datetime.now(timezone.utc).isoformat(),
                  source_library_file_id=file['library_file_id'],source_file_name=file['name'],
                  source_archive_sha256=digest(SOURCE),normalized_csv_sha256=digest(csv_path),
                  decisions=counts,accepted_evidence=24,distinct_accepted_pairs=17,
                  unresolved_work_candidates_retained=True,quote_and_context_checks_passed=True,
                  original_prediction_replay=replay,graph_import_performed=False,
                  evidence_policy='Human decisions are an overlay. Raw predictions and old held-out gold remain unchanged. Unresolved/Reject rows never create BASED_ON or new Work nodes.',
                  alias_policy='Only source-supported Frankenstein title and Paul Tremblay author variants were explicitly reconciled; The Tearsmith uses its existing alias.',
                  hashes={name:digest(OUT/name) for name in ['human_review_overlay.jsonl','accepted_evidence.jsonl','excluded_and_unresolved.jsonl','accepted_pairs.json']})
    write(OUT / 'validation_report.json',report)
    print(json.dumps({k:report[k] for k in ['status','decisions','accepted_evidence','distinct_accepted_pairs','unresolved_work_candidates_retained']}),flush=True)
    return report


if __name__ == '__main__':
    prepare()
