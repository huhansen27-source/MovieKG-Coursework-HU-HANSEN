"""Frozen evaluation adapters and exact micro metrics, independent of gold data."""
import re
from datetime import datetime

POLICY_VERSION='1.0.0'

def entity_key(entity):
    return (entity['label'],entity['start'],entity['end'])

def relation_key(relation,entities):
    return (relation['type'],entity_key(entities[relation['head']]),entity_key(entities[relation['tail']]))

def adapt_predictions(doc,evidence):
    """Entity endpoints are emitted before human correction or identity repair.

    Entity task: typed Movie/novel-Work mentions, including explicit descriptive
    noun phrases and coreferential movie pronouns, with exact Unicode spans.
    Metadata-only titles are not textual entity predictions.
    """
    entities={};relations={}
    def add(label,mention,identity,reason):
        if mention['start'] is None:return None
        start,end=mention['start'],mention['end']
        if not 0<=start<end<=len(doc['text']):return None
        key=(label,start,end)
        if key not in entities:
            entities[key]=dict(entity_id=f'pred:{label}:{start}:{end}',label=label,start=start,end=end,
                text=doc['text'][start:end],canonical_id=identity,matching_reason=reason)
        elif entities[key]['canonical_id']!=identity:
            entities[key]['canonical_id']=None
            entities[key]['matching_reason']='conflicting_endpoint_predictions'
        return entities[key]['entity_id']
    for r in evidence:
        movie=add('Movie',r['movie_mention_span'],r['movie_id'],r['decision_reason'])
        novel=bool(re.search(r'\bnovel\b',r['work_mention'],re.I)) or r['status']=='accepted'
        if r['decision_reason']=='explicit_non_novel_object':novel=False
        work=add('Work',r['work_mention_span'],r['work_id'],r['decision_reason']) if novel else None
        # Unresolved identity can still permit an unlinked textual relation.
        # Ambiguous movie subjects, sequel targets and type-uncertain books do not.
        positive=r['status']=='accepted' or (r['status']=='unresolved' and
            r['decision_reason'] in ['work_identity_or_novel_type_not_supported','multiple_supported_work_identities'] and novel)
        if positive and movie and work:
            key=('BASED_ON',movie,work)
            relations[key]=dict(type='BASED_ON',head=movie,tail=work,
                evidence_ids=sorted(set(relations.get(key,{}).get('evidence_ids',[])+[r['evidence_id']])),
                identity_status=r['status'])
    return dict(document_id=doc['document_id'],text_sha256=doc['text_sha256'],
        policy_version=POLICY_VERSION,entities=list(entities.values()),relations=list(relations.values()))

def prf(tp,fp,fn):
    return dict(tp=tp,fp=fp,fn=fn,precision=tp/(tp+fp) if tp+fp else 0.0,
        recall=tp/(tp+fn) if tp+fn else 0.0,f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0)

def validate_gold(gold,doc,require_approved=True):
    if gold['document_id']!=doc['document_id'] or gold['text_sha256']!=doc['text_sha256']:
        raise ValueError('Gold text identity differs from frozen evaluation document.')
    if require_approved and not (gold.get('review_status')=='approved' and gold.get('annotation_method')=='human'
            and (gold.get('reviewer') or '').strip() and gold.get('reviewed_at_utc')):
        raise ValueError('Every evaluation document needs actual human annotation/sign-off.')
    if require_approved:
        reviewed=datetime.fromisoformat(gold['reviewed_at_utc'].replace('Z','+00:00'))
        if reviewed.tzinfo is None:raise ValueError('Human review timestamp must include a timezone.')
        if not gold['entities'] and not gold.get('no_entities_confirmed'):
            raise ValueError('Empty entity annotation requires explicit human confirmation.')
        if not gold['relations'] and not gold.get('no_positive_relations_confirmed'):
            raise ValueError('No-positive-relation annotation requires explicit human confirmation.')
    ids={};keys=set()
    for entity in gold['entities']:
        if entity['entity_id'] in ids or entity['label'] not in ['Movie','Work']:
            raise ValueError('Duplicate entity ID or unsupported entity type.')
        if not (isinstance(entity['start'],int) and isinstance(entity['end'],int) and
                0<=entity['start']<entity['end']<=len(doc['text'])):
            raise ValueError('Invalid human mention offsets.')
        if doc['text'][entity['start']:entity['end']]!=entity['text']:
            raise ValueError('Human mention text does not match offsets.')
        if entity_key(entity) in keys:raise ValueError('Duplicate human mention.')
        identity=entity.get('canonical_id')
        if identity and entity['label']=='Movie' and not re.fullmatch(r'tt\d+',identity):
            raise ValueError('Movie gold identity must use IMDb tconst.')
        if identity and entity['label']=='Work' and (not entity.get('identity_source_url') or not entity.get('identity_context')):
            raise ValueError('Resolved novel gold identities require a source URL and context.')
        ids[entity['entity_id']]=entity;keys.add(entity_key(entity))
    relations=set()
    for relation in gold['relations']:
        if relation['type']!='BASED_ON' or relation['head'] not in ids or relation['tail'] not in ids:
            raise ValueError('Invalid gold relation or endpoint.')
        if ids[relation['head']]['label']!='Movie' or ids[relation['tail']]['label']!='Work':
            raise ValueError('Gold BASED_ON must point Movie -> novel Work.')
        if not (0<=relation['support_start']<relation['support_end']<=len(doc['text'])):
            raise ValueError('Gold relation needs a supporting passage.')
        if doc['text'][relation['support_start']:relation['support_end']]!=relation['evidence_text']:
            raise ValueError('Gold relation evidence is not exact text.')
        key=relation_key(relation,ids)
        if key in relations:raise ValueError('Duplicate gold relation.')
        relations.add(key)

def score(predictions,gold):
    pred={p['document_id']:p for p in predictions};reference={g['document_id']:g for g in gold}
    if len(pred)!=len(predictions) or len(reference)!=len(gold) or set(pred)!=set(reference):
        raise ValueError('Both methods and human labels must cover the same documents exactly once.')
    sums={k:[0,0,0] for k in ['entities','relations','text_relations','Movie','Work']}
    matching=dict(predicted_mentions=0,checked_mentions=0,correct=0,incorrect_resolved=0,
        unresolved_checked=0,unresolved_total=0,excluded_reference_identity_uncertain=0)
    reference_relations_without_resolved_ids=0
    details=[]
    for docid,p in pred.items():
        g=reference[docid]
        pids={e['entity_id']:e for e in p['entities']};gids={e['entity_id']:e for e in g['entities']}
        pkeys={entity_key(e) for e in p['entities']};gkeys={entity_key(e) for e in g['entities']}
        for category in ['entities','Movie','Work']:
            a=pkeys if category=='entities' else {k for k in pkeys if k[0]==category}
            b=gkeys if category=='entities' else {k for k in gkeys if k[0]==category}
            for i,n in enumerate([len(a&b),len(a-b),len(b-a)]):sums[category][i]+=n
        a={relation_key(r,pids) for r in p['relations']}
        b={relation_key(r,gids) for r in g['relations']}
        for i,n in enumerate([len(a&b),len(a-b),len(b-a)]):sums['text_relations'][i]+=n
        def grounded(relations,ids):
            return {(relation_key(r,ids),ids[r['head']]['canonical_id'],ids[r['tail']]['canonical_id'])
                for r in relations if ids[r['head']].get('canonical_id') and ids[r['tail']].get('canonical_id')}
        a=grounded(p['relations'],pids);b=grounded(g['relations'],gids)
        reference_relations_without_resolved_ids+=len(g['relations'])-len(b)
        for i,n in enumerate([len(a&b),len(a-b),len(b-a)]):sums['relations'][i]+=n
        by_span={entity_key(e):e for e in g['entities']}
        for entity in p['entities']:
            expected=by_span.get(entity_key(entity))
            identity=entity.get('canonical_id')
            matching['predicted_mentions']+=1
            if identity is None:matching['unresolved_total']+=1
            if expected is not None and not expected.get('canonical_id'):
                decision='excluded_reference_identity_uncertain'
                matching[decision]+=1
            else:
                matching['checked_mentions']+=1
                if identity is None:decision='unresolved_checked'
                elif expected is not None and identity==expected['canonical_id']:decision='correct'
                else:decision='incorrect_resolved'
                matching[decision]+=1
            details.append(dict(document_id=docid,label=entity['label'],start=entity['start'],end=entity['end'],
                mention=entity['text'],predicted_id=identity,gold_id=expected.get('canonical_id') if expected else None,
                result=decision))
    assert matching['checked_mentions']==matching['correct']+matching['incorrect_resolved']+matching['unresolved_checked']
    matching['accuracy_all_checked']=matching['correct']/matching['checked_mentions'] if matching['checked_mentions'] else 0.0
    resolved=matching['correct']+matching['incorrect_resolved']
    matching['accuracy_resolved_only']=matching['correct']/resolved if resolved else 0.0
    return dict(metrics={key:prf(*counts) for key,counts in sums.items()},matching=matching,
        reference_relations_without_resolved_ids=reference_relations_without_resolved_ids,
        metric_scope='entities: exact typed mentions; relations: exact typed endpoints plus resolved canonical IDs; text_relations: unlinked endpoint-span diagnostic'),details

