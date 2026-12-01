"""Reconcile the 50-film plan and prepare reviewed development facts offline.

Uses archived Library reads and local source exports. Does not connect to Neo4j,
modify frozen evaluation artifacts, fetch evaluation prose, or import facts.
"""
import csv
import hashlib
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw/expansion50'
OUT = ROOT / 'outputs/task2/expansion50/preparation'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sheet_records(payload, name, first_column):
    structured = payload['structuredContent']
    if 'structuredContent' in structured:
        structured = structured['structuredContent']
    file = structured['results'][0]
    text = '\n'.join(file['content'])
    parts = re.split(r'<PARSED TEXT FOR SHEET: \d+ / \d+ TABS\s+TAB NAME: ([^>]+)>', text)
    sections = dict(zip(parts[1::2], parts[2::2]))
    if name not in sections:
        raise ValueError('Missing sheet: ' + name)
    rows = list(csv.reader(io.StringIO(sections[name])))
    start = next(i for i, r in enumerate(rows) if len(r) > 1 and r[1] == first_column)
    header = rows[start][1:]
    return [dict(zip(header, r[1:])) for r in rows[start + 1:]
            if len(r) > 1 and r[0].isdigit() and r[1] and r[1] != first_column]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def write_lines(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in values), encoding='utf-8')


def write_csv(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(values[0]))
        writer.writeheader()
        writer.writerows(values)


def main():
    from prepare_evaluation import check_frozen, OUT as evaluation_out
    check_frozen()
    locked_dataset = read_json(evaluation_out / 'dataset_lock.json')
    locked_predictions = read_json(evaluation_out / 'predictions_lock.json')
    assert sha(ROOT / locked_dataset['evaluation_file']) == locked_dataset['evaluation_sha256']
    assert sha(ROOT / 'data/raw/expanded/development_all.jsonl') == locked_dataset['development_sha256']
    assert sha(evaluation_out / 'freeze.json') == locked_predictions['freeze_sha256']
    assert sha(evaluation_out / 'dataset_lock.json') == locked_predictions['dataset_lock_sha256']
    verified_prediction_artifacts = 0
    for method in locked_predictions['methods']:
        for name, digest in method['artifact_hashes'].items():
            assert sha(ROOT / method['run_directory'] / name) == digest
            verified_prediction_artifacts += 1
    candidates_path = RAW / 'library_reads/candidates_human_confirmed.json'
    facts_path = RAW / 'library_reads/development_human_confirmed.json'
    cand = sheet_records(read_json(candidates_path), 'Candidates 50', 'Candidate')
    fact_payload = read_json(facts_path)
    facts = sheet_records(fact_payload, 'Fact review', 'Candidate')
    audit = {r['Candidate']: r for r in sheet_records(fact_payload, 'AI Fact Audit', 'Candidate')}
    passages = sheet_records(fact_payload, 'Passages', 'Passage ID')
    sources = sheet_records(fact_payload, 'Sources', 'Document ID')
    assert len(cand) == 50 and len(facts) == 15 and len(passages) == 46
    assert all(r['Human decision'] == 'Confirmed' for r in cand)
    approved = [r for r in facts if r['Human decision'] == 'Approved']
    assert len(approved) == 13
    pmap = {p['Passage ID']: p for p in passages}
    assert len(pmap) == 46
    for p in passages:
        actual = hashlib.sha256(p['Full retained text or labelled excerpt'].encode()).hexdigest()
        if actual != p['Passage SHA256']:
            raise ValueError('Passage hash mismatch: ' + p['Passage ID'])

    old_path = ROOT / 'data/raw/expanded/corpus_inventory.csv'
    with old_path.open(encoding='utf-8-sig', newline='') as f:
        old_rows = list(csv.DictReader(f))
    historical = {}
    for r in old_rows:
        old = historical.setdefault(r['movie_id'], r)
        assert old['split'] == r['split']
    assert len(historical) == 25
    assert sum(r['split'] == 'development' for r in historical.values()) == 15
    assert sum(r['split'] == 'evaluation' for r in historical.values()) == 10

    manifest = []
    for mid, r in historical.items():
        manifest.append(dict(movie_id=mid, title=r['movie_title'], year=int(r['movie_year']),
                             split=r['split'], origin='preserved_original_25',
                             candidate_id=next((c['Candidate'] for c in cand if c['IMDb ID'] == mid), ''),
                             source_url=r['source_revision_url'], legacy_split_verified=True,
                             local_csv_presence='', local_csv_title='', local_csv_year='', identity_status=''))
    new = [c for c in cand if c['Proposed group'] in ('New development candidate', 'Reserved evaluation candidate')]
    assert len(new) == 25
    for c in new:
        mid = c['IMDb ID']
        if mid in historical:
            raise ValueError('New candidate overlaps original corpus: ' + mid)
        manifest.append(dict(movie_id=mid, title=c['Film title'], year=int(c['IMDb year']),
                             split='development' if c['Proposed group'] == 'New development candidate' else 'evaluation',
                             origin='human_confirmed_new_candidate', candidate_id=c['Candidate'],
                             source_url=c['Metadata source URL'], legacy_split_verified=True,
                             local_csv_presence='', local_csv_title='', local_csv_year='', identity_status=''))
    assert len(manifest) == len({r['movie_id'] for r in manifest}) == 50
    assert sum(r['split'] == 'development' for r in manifest) == 30
    assert sum(r['split'] == 'evaluation' for r in manifest) == 20
    wanted = {r['movie_id'] for r in manifest}
    movie_csv = ROOT / 'outputs/task1/movies_nodes.csv'
    with movie_csv.open(encoding='utf-8-sig', newline='') as f:
        local = {r['tconst']: r for r in csv.DictReader(f) if r['tconst'] in wanted}
    for r in manifest:
        m = local.get(r['movie_id'])
        r['local_csv_presence'] = bool(m)
        if not m:
            r['identity_status'] = 'missing_from_task1_export'
            continue
        r['local_csv_title'], r['local_csv_year'] = m['title'], m['year']
        same_year = m['year'] not in ('', '\\N') and int(float(m['year'])) == r['year']
        same_title = m['title'].casefold().strip() == r['title'].casefold().strip()
        r['identity_status'] = 'exact_id_title_year' if same_year and same_title else 'review_title_or_year_difference'

    existing = []
    for line in (ROOT / 'data/processed/work_registry_development_v2.jsonl').read_text(encoding='utf-8-sig').splitlines():
        if line.strip():
            existing.append(json.loads(line))
    work_map = {}
    accepted = []
    by_candidate = {c['Candidate']: c for c in cand}
    by_movie = {m['movie_id']: m for m in manifest}
    for f in approved:
        cid = f['Candidate']
        c = by_candidate[cid]
        a = audit[cid]
        title, author = f['Proposed literary work'], f['Proposed author']
        aliases = []
        if cid == 'C010':
            title, aliases = 'Fabbricante di lacrime', ['The Tearsmith']
        identity = (title.casefold(), author.casefold(), int(f['Work year']))
        matches = [w for w in existing if w['title'].casefold() == title.casefold() and w['author'].casefold() == author.casefold()]
        if len(matches) > 1:
            raise ValueError('Ambiguous existing work identity: ' + title)
        if identity not in work_map:
            key = json.dumps(['novel', *identity], ensure_ascii=False, separators=(',', ':'))
            wid = matches[0]['work_id'] if matches else 'work:reviewed:sha256:' + hashlib.sha256(key.encode()).hexdigest()[:24]
            work_map[identity] = dict(work_id=wid, title=title, author=author,
                                      publication_year=identity[2], kind='novel', aliases=aliases,
                                      identity_basis='Human-confirmed literary identity and exact saved source passages; title alone is not a merge rule.',
                                      existing_registry_reused=bool(matches), supporting_passage_ids=[])
        w = work_map[identity]
        support = [x.strip() for x in a['Supporting passage'].split(';') if x.strip()]
        for pid in support:
            if pid not in pmap or pmap[pid]['Candidate'] != cid:
                raise ValueError('Invalid evidence reference: ' + pid)
        w['supporting_passage_ids'].extend(x for x in support if x not in w['supporting_passage_ids'])
        assert by_movie[c['IMDb ID']]['split'] == 'development'
        readiness = by_movie[c['IMDb ID']]['identity_status']
        accepted.append(dict(movie_id=c['IMDb ID'], movie_title=c['Film title'], movie_year=int(c['IMDb year']),
                             relation='BASED_ON', work_id=w['work_id'], work_title=w['title'], work_author=w['author'],
                             work_publication_year=w['publication_year'], split='development',
                             qualifier='loosely_based_on' if cid == 'C002' else 'based_on',
                             evidence_passage_ids=support,
                             evidence=[dict(passage_id=pid, text=pmap[pid]['Full retained text or labelled excerpt'],
                                            source_url=pmap[pid]['Source URL'], source_revision_url=pmap[pid]['Revision URL'],
                                            passage_sha256=pmap[pid]['Passage SHA256'],
                                            attribution=pmap[pid]['Attribution and licence']) for pid in support],
                             human_review=dict(status='Approved', reviewer=f['Reviewer'], date=f['Review date'],
                                               source_library_file_id='libfile_c3e6d204bf3481918e4cc9f233625958',
                                               authority='Fact review Human decision cells; archived AI sign-off labels are historical and not authoritative.'),
                             method='ai_assisted_draft_then_human_confirmed_development_curation',
                             frozen_extractor_rerun=False, local_movie_identity_check=readiness,
                             ready_for_live_preflight=readiness == 'exact_id_title_year', imported=False))
    assert len(accepted) == 13 and len(work_map) == 12
    pin = [r for r in accepted if r['movie_id'] in ('tt4593060', 'tt1488589')]
    assert len({r['work_id'] for r in pin}) == 1

    known_old_dev = {c['IMDb ID'] for c in cand if c['Proposed group'] == 'Historical development record'}
    recovered = [r for r in manifest if r['origin'] == 'preserved_original_25' and r['split'] == 'development' and r['movie_id'] not in known_old_dev]
    assert len(recovered) == 7
    reserve = [dict(candidate_id=c['Candidate'], title=c['Film title'], movie_id=c['IMDb ID'],
                    disposition='reserve_only_not_in_formal_50', reason='Original seven development records recovered; preserve original corpus.')
               for c in cand if c['Proposed group'] == 'Conditional development reserve']
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(ROOT / 'data/processed/corpus_manifest_50.csv', manifest)
    write_json(OUT / 'recovered_original_development.json', recovered)
    write_json(OUT / 'reserve_disposition.json', reserve)
    write_lines(RAW / 'reviewed_passages.jsonl', passages)
    write_lines(RAW / 'reviewed_sources.jsonl', sources)
    write_lines(ROOT / 'data/processed/work_registry_expansion50_reviewed_v1.jsonl', list(work_map.values()))
    write_lines(OUT / 'human_approved_facts.jsonl', accepted)
    no_import = [dict(candidate_id=f['Candidate'], decision=f['Human decision'],
                     reason='No BASED_ON approved; no negative global claim created') for f in facts if f['Human decision'] != 'Approved']
    report = dict(prepared_at_utc=datetime.now(timezone.utc).isoformat(), films=50, development=30, evaluation=20,
                  original_25_preserved=True, recovered_development_films=recovered,
                  reserves_excluded=reserve, local_csv_movies_found=len(local),
                  local_identity_exceptions=[r for r in manifest if r['identity_status'] != 'exact_id_title_year'],
                  approved_development_facts=13, distinct_reviewed_works=12,
                  ready_for_live_preflight=sum(r['ready_for_live_preflight'] for r in accepted),
                  source_passages=46, passage_hash_checks_passed=46, excluded_unapproved_cases=no_import,
                  source_input_hashes={str(p.relative_to(ROOT)).replace('\\','/'):sha(p) for p in (candidates_path,facts_path,old_path)},
                  graph_import_performed=False, frozen_evaluation_modified=False,
                  frozen_inputs_and_methods_verified=True,
                  verified_locked_prediction_artifacts=verified_prediction_artifacts,
                  new_evaluation_texts_collected=False, new_model_calls=0,
                  note='CSV presence is not a live Neo4j check. Original source data and frozen evaluation remain unchanged. Frozen-method extraction must be rerun separately from this reviewed curation.')
    write_json(OUT / 'preparation_report.json', report)
    print(json.dumps({k:v for k,v in report.items() if k in ('films','development','evaluation','local_csv_movies_found','approved_development_facts','distinct_reviewed_works','ready_for_live_preflight','graph_import_performed')}, ensure_ascii=False))
    for r in recovered:
        print('RECOVERED',r['movie_id'],r['title'],r['year'])
    for r in report['local_identity_exceptions']:
        print('IDENTITY_REVIEW',r['movie_id'],r['title'],r['year'],'CSV:',r['local_csv_title'],r['local_csv_year'])


if __name__ == '__main__':
    main()
