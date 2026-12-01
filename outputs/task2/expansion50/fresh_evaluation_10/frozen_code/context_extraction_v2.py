"""Development-only contextual rules. Independent of original frozen extraction code."""
import hashlib
import json
import re
from text_extraction import validate_document, check_movie

VERSION = '2.0.0-dev3'
CUES = [r'\bbased\s+(?:on|upon)\b', r'\badapted\s+from\b', r'\badapts\b', r'\badaptation\s+of\b']


def canon(text):
    return ' '.join(text.replace('\u2019', "'").replace('\u2018', "'").casefold().split())


def hits(text, phrase):
    # Apostrophe folding preserves character offsets. No Unicode expansion is applied.
    folded = text.replace('\u2019', "'").replace('\u2018', "'")
    phrase = phrase.replace('\u2019', "'").replace('\u2018', "'")
    return list(re.finditer(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', folded, re.I)) if phrase else []


def sentences(text, start, end):
    """Preserve parenthetical titles, single initials and common prose abbreviations."""
    begin, depth = start, 0
    for i in range(start, end):
        char = text[i]
        if char == '(':
            depth += 1
        elif char == ')':
            depth = max(0, depth - 1)
        boundary = char in '!?' or char == '\n'
        if char == '.' and depth == 0:
            token = re.search(r'([A-Za-z]+)$', text[begin:i])
            abbreviation = token and (len(token.group(1)) == 1 or token.group(1).casefold() in {'mr','mrs','ms','dr','prof','st','jr','sr','vs','etc','lit'})
            tail = text[i+1:end]
            boundary = not abbreviation and (not tail.strip() or bool(re.match(r'\s+[A-Z\"\u201c]', tail)))
        if boundary:
            a, b = begin, i + 1
            while a < b and text[a].isspace():
                a += 1
            if a < b:
                yield a, b
            begin = i + 1
    while begin < end and text[begin].isspace():
        begin += 1
    if begin < end:
        yield begin, end


def piece(doc, start, end, role):
    return dict(document_id=doc['document_id'], start=start, end=end, text=doc['text'][start:end],
                role=role, source_revision_url=doc['source_revision_url'])


def extract(doc):
    validate_document(doc)
    text, output = doc['text'], []
    pattern = re.compile('|'.join(CUES), re.I)
    for index, part in enumerate(doc['source_passages']):
        for a, b in sentences(text, part['local_start'], part['local_end']):
            for cue in pattern.finditer(text, a, b):
                x, y = cue.end(), b
                while x < y and text[x].isspace():
                    x += 1
                while y > x and text[y-1] in ' .!?\n':
                    y -= 1
                output.append(dict(document_id=doc['document_id'],candidate_index=len(output),relation_type='BASED_ON',
                                   passage_start=a,passage_end=b,passage_text=text[a:b],cue=cue.group(),
                                   cue_start=cue.start(),cue_end=cue.end(),source_passage_index=index,
                                   work_mention=text[x:y],work_mention_span=dict(start=x,end=y,text=text[x:y])))
    return output


def related_documents(doc, documents):
    def revision(d):
        match = re.search(r'[?&]oldid=(\d+)', d['source_revision_url'])
        return match.group(1) if match else d['source_revision_url']
    return [d for d in documents if d['movie_id']==doc['movie_id'] and revision(d)==revision(doc)]


def identify(candidate, doc, registry, related):
    obj = candidate['work_mention']
    prefix = doc['text'][:candidate['cue_start']]
    titles = {canon(doc['movie_title']), canon(doc['movie_title'].rstrip('.'))}
    same_name = bool(re.search(r'\b(?:of\s+the\s+same\s+name|same[- ]name)\b', obj, re.I))
    implicit_novel = bool(re.search(r'\b(?:novel|book)\b', obj, re.I))
    anaphor = bool(re.match(r'(?:(?:the|that|this)\s+(?:book|novel)\b|one\s+of\s+(?:his|her)\s+novels\b)', obj, re.I))
    result = []
    surname_counts = {}
    for w in registry:
        surname_counts.setdefault(canon(w['author'].split()[-1]),set()).add(w['author'])
    for work in registry:
        aliases = [work['title']] + work.get('aliases',[])
        authors = [work['author']] + work.get('author_aliases',[])
        title_named = any(hits(obj,t) for t in aliases)
        author_named = any(hits(obj,a) for a in authors)
        author_context = any(hits(prefix,a) for a in authors)
        surname = work['author'].split()[-1]
        short_author = bool(hits(obj,surname)) and len(surname_counts[canon(surname)])==1 and author_context
        author = author_named or short_author
        source = []
        route = None
        scoped_link = any(identifier.get('scope')=='work' and identifier['url']==link['target_url']
                          and hits(obj,link['anchor_text']) and len(hits(doc['text'],link['anchor_text']))==1
                          for identifier in work.get('source_identifiers',[]) for link in doc.get('body_links',[]))
        if title_named and author:
            route = 'explicit_title_author_curated_novel_type'
        elif scoped_link and author and implicit_novel:
            route = 'scoped_source_link_author_novel'
        elif same_name and author and any(canon(t) in titles for t in aliases):
            route = 'explicit_same_name_author'
        elif implicit_novel and author and work.get('publication_year') and re.search(r'(?<!\d)'+str(work['publication_year'])+r'(?!\d)',obj):
            route = 'unique_author_year_curated_novel'
        elif anaphor and any(hits(prefix,t) for t in aliases) and author_context and re.search(r'\bnovel\b',prefix,re.I):
            route = 'explicit_prior_novel_anaphor'
            source.append(piece(doc,0,candidate['cue_start'],'prior_novel_identity'))
        if not route and re.search(r'\bfirst\s+(?:novel|book)\b',obj,re.I):
            for other in related:
                for a,b in sentences(other['text'],0,len(other['text'])):
                    sentence = other['text'][a:b]
                    if re.search(r'\bfirst\s+(?:novel|book)\b',sentence,re.I) and any(hits(sentence,t) for t in aliases):
                        author_any = author_named or any(hits(other['text'],name) for name in authors) or any(hits(doc['text'],name) for name in authors)
                        novel_any = bool(re.search(r'\bfirst\s+novel\b',obj+' '+other['text'],re.I))
                        if author_any and novel_any:
                            route = 'explicit_first_novel_specific_book_bridge'
                            source.append(piece(other,a,b,'specific_first_book_title'))
                            break
                if route:
                    break
        if route:
            # Keep author/novel clues as exact local evidence, including earlier sentences.
            if not source:
                source.append(piece(doc,candidate['passage_start'],candidate['passage_end'],'local_identity_evidence'))
            if short_author:
                source.append(piece(doc,0,candidate['cue_start'],'full_author_before_surname'))
            result.append((work,route,source))
    return result


def resolve(candidate, doc, registry, movies, documents, run_id, non_novels=None):
    c = dict(candidate)
    before = doc['text'][c['passage_start']:c['cue_start']]
    obj = c['work_mention']
    related = related_documents(doc,documents)
    movie, problem = check_movie(doc,movies,c)
    c.update(movie_id=movie,work_id=None,work_title=None,work_author=None,method='context_rules',method_version=VERSION,
             run_id=run_id,assertion_id=None,source_url=doc['source_url'],source_revision_url=doc['source_revision_url'],
             matching_route=None,context_evidence=[],review_status='not_human_reviewed',qualifier='loosely_based_on' if re.search(r'\bloose(?:ly)?\b',before,re.I) else 'based_on')
    relative = bool(re.search(r'\b(?:remake|film|movie)\b[^!?]*\bwhich(?:\s+itself)?\s+(?:is|was)\s*$',before,re.I))
    negated = bool(re.match(r'(?:(?:the|a|an)\s+)?(?:not|no|neither)\b',obj,re.I) or re.search(r'\b(?:not|never|neither|no)\b[^,;:.!?]{0,65}$',before,re.I))
    hypothetical = bool(re.search(r'\b(?:may|might|could|would|rumou?red|planned|proposed)\b[^,;:.!?]{0,90}$',before,re.I))
    non_novel = bool(re.match(r'(?:the\s+|a\s+|an\s+|original\s+|\d{4}\s+)*(?:film|movie|screenplay|television|tv|comic|manga|video\s+game|short\s+story|series)\b',obj,re.I))
    title_hits = [m for title in [doc['movie_title'],doc['movie_title'].rstrip('.')] for m in hits(before,title)]
    explicit_movie = bool(title_hits)
    pronoun = bool(re.search(r'\b(?:It|The film|This film|The movie|This movie)\b',before,re.I))
    local_prefix = doc['text'][:c['cue_start']]
    prior_anchor = any(hits(local_prefix,title) for title in [doc['movie_title'],doc['movie_title'].rstrip('.')])
    lead_anchor = any(other['source_passages'][0]['section']=='Lead' and any(hits(other['text'],title) for title in [doc['movie_title'],doc['movie_title'].rstrip('.')]) for other in related)
    screenplay_context = bool(re.search(r'\bscreenplay\b',before,re.I)) and prior_anchor
    participial = bool(re.match(r'^\s*(?:(?:an?|loosely)\s+)?$',before,re.I)) and prior_anchor
    stage = bool(re.search(r'\b(?:bought|rights|option|attached|announced|set\s+to|in\s+development|development\s+on)\b',before,re.I))
    explicit_present = explicit_movie and bool(re.search(r'\bis\b',before,re.I))
    grammatical_subject = re.match(r'^\s*(.+?)\s+(?:is|was)\b',before,re.I)
    wrong_subject = False
    if grammatical_subject:
        subject = grammatical_subject.group(1)
        title_start = any(h.start()==0 and (not subject[h.end():].strip() or subject[h.end():].lstrip().startswith(('(',',')))
                          for t in [doc['movie_title'],doc['movie_title'].rstrip('.')] for h in hits(subject,t))
        generic_subject = bool(re.match(r'^(?:it|(?:the|this)\s+(?:film|movie|screenplay))$',subject,re.I))
        wrong_subject = not (title_start or generic_subject)
    known_non_novel = any(hits(obj,w['title']) and hits(obj,w['author']) for w in non_novels or [])
    if negated or hypothetical or non_novel:
        status,reason='rejected','negated_adaptation' if negated else 'hypothetical_adaptation' if hypothetical else 'explicit_non_novel_object'
    elif relative:
        status,reason='unresolved','indirect_remake_chain_only'
    elif stage and not explicit_present:
        status,reason='unresolved','development_stage_identity_requires_review'
    elif problem:
        status,reason='unresolved',problem
    elif wrong_subject:
        status,reason='unresolved','explicit_subject_conflicts_with_article_movie'
    elif not (explicit_movie or (pronoun and (prior_anchor or lead_anchor)) or screenplay_context or participial):
        status,reason='unresolved','movie_subject_not_explicitly_anchored'
    elif re.search(r'\b(?:sequel|prequel)\s+to\b',obj,re.I):
        status,reason='unresolved','different_work_reference'
    elif known_non_novel:
        status,reason='rejected','curated_non_novel_work'
    else:
        matches = identify(c,doc,registry,related)
        if len(matches)==1:
            work,route,contexts=matches[0]
            c.update(work_id=work['work_id'],work_title=work['title'],work_author=work['author'],matching_route=route,context_evidence=contexts)
            c['assertion_id']='assertion:sha256:'+hashlib.sha256(json.dumps([movie,'BASED_ON',work['work_id']],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            status,reason='accepted','automatic_context_and_identity_guards_passed'
        else:
            status,reason='unresolved','ambiguous_work_identity' if matches else 'work_identity_or_novel_type_not_supported'
    c.update(status=status,decision_reason=reason)
    c['evidence_id']='context-evidence:sha256:'+hashlib.sha256(json.dumps([run_id,c['document_id'],c['cue_start'],c['cue_end'],c['movie_id'],c['work_id']],separators=(',',':')).encode()).hexdigest()
    validate_record(c,doc,{d['document_id']:d for d in documents})
    return c


def validate_record(record, doc, docs):
    assert doc['text'][record['passage_start']:record['passage_end']]==record['passage_text']
    span = record['work_mention_span']
    assert doc['text'][span['start']:span['end']]==span['text']
    for context in record['context_evidence']:
        source = docs[context['document_id']]
        assert source['text'][context['start']:context['end']]==context['text']
        assert source['movie_id']==doc['movie_id'] and source in related_documents(doc,list(docs.values()))
    if record['status']=='accepted':
        assert record['movie_id'] and record['work_id'] and record['assertion_id'] and record['matching_route']
