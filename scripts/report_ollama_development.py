"""Summarize the completed 30-film development run, without computing accuracy."""
import csv
from collections import Counter

from graph_io import ROOT
from ingest_development_review import digest, load, read, write
from prepare_evaluation import OUT as EVAL, check_frozen
from prepare_llm_development import OUT


def main():
    check_frozen()
    lock = load(EVAL/'dataset_lock.json')
    predictions = load(EVAL/'predictions_lock.json')
    assert digest(ROOT/lock['evaluation_file']) == lock['evaluation_sha256']
    assert digest(EVAL/'freeze.json') == predictions['freeze_sha256']
    assert digest(EVAL/'dataset_lock.json') == predictions['dataset_lock_sha256']
    for method in predictions['methods']:
        for name, sha in method['artifact_hashes'].items():
            assert digest(ROOT/method['run_directory']/name) == sha
    latest = load(OUT/'latest_ollama_run.json')
    run = OUT/latest['run_directory']
    requests = read(OUT/'requests.jsonl')
    assert digest(OUT/'requests.jsonl') == latest['requests_sha256']
    expected = {r['request_id']:r for r in requests}
    assert len(expected) == len(latest['results']) == latest['requests_planned'] == 30
    assert {r['request_id'] for r in latest['results']} == set(expected)
    rule_path = ROOT/latest['rule_archive']['run_directory']/'evidence.jsonl'
    assert digest(rule_path) == latest['rule_archive']['evidence_sha256']
    rules = read(rule_path)
    sources, statuses, outcomes = Counter(), Counter(), Counter()
    films, relation_audit = [], []
    totals = Counter()
    for r in latest['results']:
        request = expected[r['request_id']]['user_payload']
        mid = r['movie_id']
        assert request['movie_id'] == mid
        docs = {d['document_id']:d for d in request['documents']}
        subset = [x for x in rules if x['document_id'] in docs]
        target = run/mid
        sources[r.get('response_source','request_error')] += 1
        statuses[r['status']] += 1
        counts = Counter()
        raw_path = target/'raw_response.json'
        if raw_path.exists():
            counts['raw_responses_retained'] = 1
            if r['response_source']=='archived_raw':
                assert digest(raw_path)==digest(ROOT.parent/r['reused_from']/'raw_response.json')
        if (target/'record_screening.json').exists():
            checks = load(target/'record_screening.json')
            counts.update({k:checks[k] for k in ['invalid_entities','invalid_relations','raw_relations','raw_supported_relations']})
            outcomes.update(checks['relation_outcomes'])
            raw = load(raw_path)
            import json
            parsed = json.loads(raw['message']['content'])
            aliases = load(target/'request.json')['document_aliases']
            model_docs = {aliases[d['document_id']]:d for d in parsed['documents']}
            for row in checks['records']:
                if row['record_type']!='relations':
                    continue
                rel = model_docs[row['document_id']]['relations'][row['raw_index']]
                relation_audit.append(dict(movie_id=mid,movie_title=request['movie_title'],document_id=row['document_id'],
                    source_revision_url=docs[row['document_id']]['source_revision_url'],raw_index=row['raw_index'],
                    model_status=row['model_status'],work_title=rel.get('work_title'),work_author=rel.get('work_author'),
                    work_kind=rel.get('work_kind'),quote=rel.get('evidence',{}).get('text'),
                    span_status=row['span_status'],screening_outcome=row['outcome'],
                    reason='; '.join(row.get('reasons',[])) or row.get('reason',''),human_decision='Pending'))
        totals.update(counts)
        films.append(dict(movie_id=mid,movie_title=request['movie_title'],documents=len(docs),run_status=r['status'],
                          response_source=r.get('response_source','request_error'),
                          rule_candidates=len(subset),rule_accepted=sum(x['status']=='accepted' for x in subset),
                          rule_rejected=sum(x['status']=='rejected' for x in subset),
                          rule_unresolved=sum(x['status']=='unresolved' for x in subset),
                          raw_model_relations=r.get('raw_relations'),raw_supported=r.get('raw_supported_relations'),
                          invalid_entities=r.get('invalid_entities'),invalid_relations=r.get('invalid_relations'),
                          source_guarded=r.get('relation_outcomes',{}).get('source_guarded',0) if 'relation_outcomes' in r else None,
                          rule_aligned=r.get('relation_outcomes',{}).get('rule_aligned_candidate',0) if 'relation_outcomes' in r else None))
    for path, rows in [(run/'per_film_comparison.csv',films),(run/'relation_review.csv',relation_audit)]:
        if rows:
            with path.open('w',encoding='utf-8-sig',newline='') as file:
                writer=csv.DictWriter(file,fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    assert sum(x['documents'] for x in films)==96
    assert sum(outcomes.values()) == totals['raw_relations']
    rule_counts = Counter()
    for row in films:
        for name in ('candidates','accepted','rejected','unresolved'):
            rule_counts[name] += row['rule_'+name]
    report = dict(run_directory=run.relative_to(ROOT).as_posix(),model=latest['model'],
                  model_digest=latest['model_metadata']['digest'],ollama_version=latest['ollama_version'],
                  films=30,documents=96,response_sources=dict(sources),request_statuses=dict(statuses),
                  model_record_counts=dict(totals),screening_outcomes=dict(outcomes),context_rule_counts=dict(rule_counts),
                  old_frozen_artifacts_verified=True,independent_metrics=None,graph_writes=False)
    write(run/'development_comparison.json',report)
    lines = ['# Full local Qwen development comparison', '', 'HU HANSEN | 7 November 2026', '',
             f"Qwen processed the 30-film development batch (96 documents), using {sources['new_inference']} new responses and {sources['archived_raw']} matching archived responses. "
             f"{totals['raw_responses_retained']} raw responses were retained. Request outcomes: {dict(statuses)}.", '',
             '| Diagnostic | Count |','| --- | ---: |']
    for label,value in [('Context-rule candidates',rule_counts['candidates']),('Context-rule automatic accepts',rule_counts['accepted']),
                        ('Raw model relations in structurally readable responses',totals['raw_relations']),
                        ('Raw model labels of supported in those responses',totals['raw_supported_relations']),
                        ('Invalid entity records',totals['invalid_entities']),('Invalid relation records',totals['invalid_relations'])]:
        lines.append(f'| {label} | {value} |')
    lines += [f"| Screening: {name} | {value} |" for name,value in sorted(outcomes.items())]
    lines += ['', 'Quote validation operates per record. An ambiguous or changed quote is not repaired; unrelated valid records remain available. A locally aligned candidate requires agreement with a contextual-rule record at the same evidence span, including novel type, title and author. It is a hybrid screening outcome, not independent model correctness or human approval.',
              '', 'The remake-chain and early-project guards act on the attributed evidence, not the film ID alone. A guarded passage does not invalidate other direct evidence about the same movie and work.',
              '', 'The raw model labels and the screening outcomes are retained separately. A failed request or invalid document envelope is not a no-relation prediction. Counts are descriptive because the development corpus has no exhaustive reference labels and the screening uses the contextual rules. No precision, recall, F1, independent evaluation or graph import is claimed.',
              '', 'Original evaluation locks and historical prediction hashes were verified. No new evaluation prose was used.',
              '', 'Artifacts: `'+report['run_directory']+'/`. See `per_film_comparison.csv`, `relation_review.csv`, `development_comparison.json` and the per-film raw and screened files.']
    (ROOT/'docs/ollama_full_development_comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(report)


if __name__ == '__main__':
    main()
