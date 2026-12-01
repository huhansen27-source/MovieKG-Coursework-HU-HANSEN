"""Keep model output, exact-span validation and conservative source screening separate."""
import copy
from collections import Counter

from graph_io import ROOT
from ingest_development_review import digest, load, read
from prepare_llm_development import validate_response


def rule_index(requests):
    pointer = load(ROOT/'outputs/task2/expansion50/context_development_v2/latest_run.json')
    run = ROOT/pointer['run_directory']
    manifest = load(run/'run.json')
    for name in ('input_documents.jsonl', 'evidence.jsonl'):
        if digest(run/name) != manifest['hashes'][name]:
            raise ValueError(f'Context rule archive changed: {name}')
    docs = {d['document_id']:d for d in read(run/'input_documents.jsonl')}
    index = {}
    for request in requests:
        for d in request['user_payload']['documents']:
            source = docs[d['document_id']]
            if source['split'] != 'development' or source['text'] != d['text']:
                raise ValueError('Rule and model source documents differ.')
            index[d['document_id']] = []
    for row in read(run/'evidence.jsonl'):
        if row['document_id'] in index:
            index[row['document_id']].append(row)
    return index, dict(run_directory=pointer['run_directory'], evidence_sha256=manifest['hashes']['evidence.jsonl'])


def attribution(relation, rules):
    if relation['status'] != 'supported':
        return 'model_'+relation['status'], []
    span = relation['evidence']
    matches = [r for r in rules if r['passage_start'] <= span['start'] < span['end'] <= r['passage_end']]
    blockers = [r['decision_reason'] for r in matches if r['status'] == 'rejected' or
                r['decision_reason'] in ('indirect_remake_chain_only', 'development_stage_identity_requires_review',
                                         'explicit_subject_conflicts_with_article_movie')]
    if blockers:
        return 'source_guarded', sorted(set(blockers))
    accepted = [r for r in matches if r['status'] == 'accepted']
    if not accepted:
        return 'attribution_needs_review', ['no_accepted_rule_evidence_at_this_span']
    fold = lambda s: ' '.join((s or '').casefold().split())
    if relation['work_kind'] != 'novel' or not any(
            fold(relation['work_title']) == fold(r['work_title']) and
            fold(relation['work_author']) == fold(r['work_author']) for r in accepted):
        return 'identity_needs_review', ['novel_type_title_or_author_not_aligned']
    return 'rule_aligned_candidate', []


def screen(response, aliases, request, rules, ground):
    # Validate document coverage first. Then isolate errors to the offending record.
    raw_docs = response['documents']
    if not isinstance(raw_docs, list) or any(
            not isinstance(d[k], list) for d in raw_docs for k in ('entities','relations')):
        raise ValueError('Invalid document or record lists.')
    empty = dict(movie_id=response['movie_id'], documents=[
        dict(document_id=d['document_id'], entities=[], relations=[]) for d in raw_docs])
    result, _, _ = ground(empty,aliases,request)
    checks, corrections = [], []
    for i, d in enumerate(raw_docs):
        did = aliases[d['document_id']]
        for kind in ('entities','relations'):
            for j, record in enumerate(d[kind]):
                check = dict(document_id=did, record_type=kind, raw_index=j)
                if kind == 'relations' and isinstance(record,dict):
                    check['model_status'] = record.get('status')
                one = copy.deepcopy(empty)
                one['documents'][i][kind].append(record)
                try:
                    grounded, fixes, _ = ground(one,aliases,request)
                except (KeyError, TypeError, ValueError, AssertionError, AttributeError) as exc:
                    checks.append(dict(**check, span_status='invalid', outcome='invalid_record', reason=str(exc)))
                    continue
                good = grounded['documents'][i][kind][0]
                result['documents'][i][kind].append(good)
                corrections.extend(dict(**fix, record_type=kind, raw_index=j) for fix in fixes)
                status, reasons = attribution(good,rules.get(did,[])) if kind=='relations' else ('grounded_entity',[])
                checks.append(dict(**check, span_status='valid', outcome=status, reasons=reasons))
    validate_response(result,request)
    return result, corrections, dict(
        document_coverage_valid=True, records=checks,
        invalid_entities=sum(c['span_status']=='invalid' and c['record_type']=='entities' for c in checks),
        invalid_relations=sum(c['span_status']=='invalid' and c['record_type']=='relations' for c in checks),
        raw_relations=sum(c['record_type']=='relations' for c in checks),
        raw_supported_relations=sum(c.get('model_status')=='supported' for c in checks),
        relation_outcomes=dict(Counter(c['outcome'] for c in checks if c['record_type']=='relations')),
        semantic_claims_independently_verified=False, graph_import_performed=False)
