"""Frozen adapters for the new 10-film hold-out. Never consult reference labels."""
import re

from evaluation_metrics import adapt_predictions


def norm(s):
    return ' '.join((s or '').replace('’', "'").casefold().split())


def context_predictions(doc, records):
    adapted = []
    for row in records:
        a, b = row['passage_start'], row['cue_start']
        prefix = doc['text'][a:b]
        # Do not turn article metadata into a mention. Require an actual subject
        # span within the candidate sentence; no cross-paragraph endpoint repair.
        names = [doc['movie_title'], doc['movie_title'].rstrip('.')]
        options = [m for n in names if n for m in re.finditer(
            r'(?<!\w)'+re.escape(n)+r'(?!\w)', prefix, re.I)]
        hit = min(options,key=lambda m:(m.start(),-len(m.group()))) if options else re.match(
            r'\s*(It|The film|This film|The movie|This movie)\b', prefix, re.I)
        if hit:
            i,j = hit.span(1 if hit.lastindex else 0)
            mention = dict(start=a+i,end=a+j,text=doc['text'][a+i:a+j])
        else:
            mention = dict(start=None,end=None,text=doc['movie_title'])
        adapted.append(dict(row,movie_mention_span=mention))
    return adapt_predictions(doc,adapted)


def work_id(title, author, registry):
    if not title or not author:
        return None
    matches = {w['work_id'] for w in registry if w['kind']=='novel' and
               norm(title) in {norm(t) for t in [w['title']]+w.get('aliases',[])} and
               norm(author) in {norm(a) for a in [w['author']]+w.get('author_aliases',[])}}
    return next(iter(matches)) if len(matches)==1 else None


def qwen_predictions(doc, output, registry, screening, hybrid=False):
    entities, relations, info = {}, {}, {}
    for row in output['entities']:
        label = row['entity_type']
        title, author = row['canonical_title'], row['author']
        identity = work_id(title,author,registry) if label=='Work' else (
            doc['movie_id'] if norm(title)==norm(doc['movie_title']) else None)
        if label=='Work' and row['kind']!='novel' and not identity:
            continue
        key=(label,row['start'],row['end'])
        eid=f'qwen:{label}:{row["start"]}:{row["end"]}'
        if key in entities:
            if entities[key]['canonical_id']!=identity:
                entities[key]['canonical_id']=None
                info[eid]=('', '')
            continue
        entities[key]=dict(entity_id=eid,label=label,start=row['start'],end=row['end'],text=row['text'],
                           canonical_id=identity,matching_reason='frozen_title_author_registry_or_movie_title')
        info[eid]=norm(title),norm(author)
    decisions=[r for r in screening if r['document_id']==doc['document_id'] and
               r['record_type']=='relations' and r['span_status']=='valid']
    assert len(decisions)==len(output['relations'])
    for rel, decision in zip(output['relations'],decisions):
        if hybrid and decision['outcome']!='rule_aligned_candidate':
            continue
        if rel['status']!='supported' or rel['subject_movie_id']!=doc['movie_id'] or rel['work_kind']!='novel':
            continue
        a,b=rel['evidence']['start'],rel['evidence']['end']
        title,author=norm(rel['work_title']),norm(rel['work_author'])
        # Require visible endpoints in the same document. The film mention
        # must be before or inside the evidence. The Work mention must overlap
        # evidence and not conflict with any supplied title or author.
        heads=[e for e in entities.values() if e['label']=='Movie' and
               e['canonical_id']==doc['movie_id'] and e['start']<b]
        tails=[e for e in entities.values() if e['label']=='Work' and e['start']<b and a<e['end'] and
               (not title or not info[e['entity_id']][0] or title==info[e['entity_id']][0]) and
               (not author or not info[e['entity_id']][1] or author==info[e['entity_id']][1])]
        if not heads or len(tails)!=1:
            continue
        head=max(heads,key=lambda e:(e['start'],-e['end']))
        h,t=head['entity_id'],tails[0]['entity_id']
        relations[h,t]=dict(type='BASED_ON',head=h,tail=t)
    return dict(document_id=doc['document_id'],text_sha256=doc['text_sha256'],
                policy_version='fresh-exact-spans-v1',entities=list(entities.values()),
                relations=list(relations.values()))
