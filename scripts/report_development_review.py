"""Independently validate human-review graph answers and archive the audit result."""
import csv
import hashlib
import json
from graph_io import ROOT
from ingest_development_review import OUT, read, load, write
from prepare_evaluation import check_frozen, OUT as EVALUATION
from validate_text_extraction_run import validate


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report = load(OUT / 'latest_execution.json')
    assert report['status']=='complete'
    assert report['repeated']==dict(nodes_created=0,relationships_created=0,human_evidence_added=0)
    run = ROOT / report['run_directory']
    after = load(run / 'after_graph.json')
    results = load(run / 'after/results.json')
    with (ROOT / 'data/processed/corpus_manifest_50.csv').open(encoding='utf-8-sig',newline='') as f:
        movies = {r['movie_id'] for r in csv.DictReader(f)}
    pairs = {(e['movie_id'],e['work_id']) for e in after['relations']}
    staff, directors = {},set()
    with (ROOT / 'movie_person_edges.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r['tconst'] in movies:
                staff.setdefault(r['tconst'],set()).add((r['nconst'],r['category']))
                if r['category']=='director':
                    directors.add((r['nconst'],r['tconst']))
    expected_q4 = {(d,m,w) for m,w in pairs if m in movies for d,film in directors if film==m}
    assert {(r['director_id'],r['movie_id'],r['work_id']) for r in results['Q4_all_corpus_directors']}==expected_q4
    expected_q5 = {(a,b,w) for a,w in pairs if a in movies for b,other in pairs if b in movies and a<b and w==other}
    assert {(r['first_movie_id'],r['second_movie_id'],r['work_id']) for r in results['Q5_all_corpus_shared_works']}==expected_q5
    for r in results['Q5_all_corpus_shared_works']:
        for side in ['first','second']:
            assert {(p['person_id'],p['role']) for p in r[side+'_movie_staff']}==staff.get(r[side+'_movie_id'],set())
    check_frozen()
    lock = load(EVALUATION / 'dataset_lock.json')
    predictions = load(EVALUATION / 'predictions_lock.json')
    assert sha(ROOT / lock['evaluation_file'])==lock['evaluation_sha256']
    assert sha(ROOT / 'data/raw/expanded/development_all.jsonl')==lock['development_sha256']
    assert sha(EVALUATION / 'freeze.json')==predictions['freeze_sha256']
    assert sha(EVALUATION / 'dataset_lock.json')==predictions['dataset_lock_sha256']
    frozen_files = 0
    for method in predictions['methods']:
        for name,digest in method['artifact_hashes'].items():
            assert sha(ROOT / method['run_directory'] / name)==digest
            frozen_files += 1
    automatic = ROOT / 'outputs/task2/expansion50/automatic_development_complete'
    latest = load(automatic / 'latest_run.json')
    replay = [validate(automatic / 'runs' / r['run_id']) for r in latest['results']]
    overlay = read(run / 'human_review_overlay.jsonl')
    unresolved = [r for r in overlay if r['decision']=='Unresolved']
    assert len(unresolved)==3 and all(r['work_candidate']['title'] and r['work_candidate']['author'] and r['work_candidate']['year'] for r in unresolved)
    expected_new = {'tt9214832','tt9288822','tt1016150','tt15679400'}
    before_pairs = {(e['movie_id'],e['work_id']) for e in load(run / 'before_graph.json')['relations']}
    new_pairs = sorted(pairs-before_pairs)
    assert {m for m,w in new_pairs}==expected_new and len(new_pairs)==4
    checks = dict(passed=True,independent_q4_csv_join=True,independent_q5_pairs_and_staff_join=True,
                  original_frozen_inputs_and_predictions_unchanged=True,frozen_prediction_artifacts_verified=frozen_files,
                  expanded_automatic_runs_exact_replay=replay,unresolved_work_candidates_retained=True,
                  verified_new_movie_work_pairs=[dict(movie_id=m,work_id=w) for m,w in new_pairs],
                  input_hashes={name:sha(run/name) for name in ['human_review_overlay.jsonl','accepted_evidence.jsonl','excluded_and_unresolved.jsonl','validation_report.json']},
                  note='Human curation after development audit, not improved automatic accuracy. The 28 rows are only the old improved method unresolved subset, not exhaustive gold.')
    write(run / 'independent_verification.json',checks)
    lines = ['# Human-reviewed development evidence integration', '',
             'Student: HU HANSEN. Review date: 7 November 2026. Source: manual_unresolved_improved_28_reviewed.csv.', '',
             '## Audit decisions', '',
             'The 28 previously unresolved predictions received 24 Accept, 1 Reject and 3 Unresolved decisions. Reviewers and dates are retained. All human support quotations match saved source text or explicit same-article context. Original raw predictions, automatic decisions and held-out gold were not changed.', '',
             'The 24 accepted evidence records resolve to 17 unique film/novel pairs. Thirteen of these pairs were already in the graph. Four new pairs were added:', '']
    for mid,wid in new_pairs:
        e = next(e for e in overlay if e['movie_id']==mid and e['decision']=='Accept')
        lines.append('- '+e['movie_title']+' -> '+e['work']['title']+' ('+e['work']['author']+').')
    lines += ['', '## Graph counts', '', '| Element | Before | After |', '| --- | ---: | ---: |']
    for name,value in report['before_counts'].items():
        lines.append(f"| {name} | {value:,} | {report['after_counts'][name]:,} |")
    lines += ['', 'The first application added 4 Work nodes, 4 BASED_ON relationships and 24 human evidence records. Existing Work identities and all previous relation metadata/evidence were preserved. A repeat application added zero nodes, zero relationships and zero evidence records.', '',
              '## Unresolved and out-of-scope records', '',
              'The three Unresolved records retain their human work title, author, type and year in the audit layer. They never create a relationship or a new standalone Work node. They are:', '']
    for e in unresolved:
        lines.append('- '+e['review_item']+': '+e['movie_title']+'; work candidate '+e['work_candidate']['title']+'; relation_supported=uncertain.')
    lines += ['', 'The Last Duel record is rejected from the novel-only model because its literary source is nonfiction. Its relation_supported=yes and identified work remain in the audit: rejection from scope is not a claim that the real-world adaptation is false.', '',
              'The Pinocchio remake-chain record remains Unresolved. Its separately approved Literary Hub direct evidence remains valid, so the existing graph relation is retained. The same distinction applies to The Amateur: the uncertain 2006 project does not invalidate direct evidence about the 2025 film.', '',
              'Title and author variants were reconciled explicitly: The Tearsmith uses the existing Fabbricante di lacrime alias; Frankenstein; or, The Modern Prometheus reuses the existing Frankenstein identity; Paul Tremblay uses the existing Paul G. Tremblay work identity. Human wording and missing year fields are preserved separately from canonical registry properties.', '',
              '## Query comparison', '', '| Query | Before rows | After rows |', '| --- | ---: | ---: |']
    for r in report['expanded_questions']:
        lines.append(f"| {r['question']} | {r['before_rows']} | {r['after_rows']} |")
    lines += ['', 'The original fixed Q1-Q5 answers remain unchanged. The wider Q4 joins IMDb director credits with reviewed literary-adaptation facts; the wider Q5 retains both principal-credit lists for each shared-novel pair. Independent CSV joins validate both result sets.', '',
              '## Reproducibility and limits', '',
              'Both complete-development automatic runs replay exactly. The original frozen methods, data locks and '+str(frozen_files)+' locked prediction artifacts pass hash checks. No new evaluation prose was accessed for this audit.', '',
              'The normalized reviewed CSV and archived Library parsed read are in data/annotations/expansion50/. The normalized CSV is a derivative, not a byte-for-byte claim about the upload. Accepted, rejected and unresolved audit records, input hashes, before/after snapshots and query CSVs are archived under `'+report['run_directory']+'/`.', '',
              'Current graph-import success does not establish automatic extractor precision/recall/F1. This is an assisted development audit of only 28 unresolved predictions. Unreviewed automatic accepts, rejected candidates and no-candidate documents are not exhaustive reference annotation. A justified new method/LLM comparison, method freeze before new evaluation collection, independent evaluation and an empty-database rebuild of the extension remain outstanding.']
    text = '\n'.join(lines)+'\n'
    (ROOT / 'docs/expansion50_human_review_results.md').write_text(text,encoding='utf-8')
    (run / 'comparison.md').write_text(text,encoding='utf-8')
    print('HUMAN_REVIEW_INDEPENDENT_VERIFICATION_PASS',json.dumps(report['after_counts']),flush=True)


if __name__=='__main__':
    main()
