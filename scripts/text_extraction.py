"""Deterministic adaptation extraction and conservative, provenance-aware matching.

This module never writes to Neo4j. A curated work registry is a gazetteer,
not an extraction answer file. Unknown or ambiguous works remain unresolved.
"""
import hashlib
import json
import re
import unicodedata

VERSION = '1.0.2'
BASE_CUES = [r'\bbased\s+on\b']
EXTRA_CUES = [r'\badapted\s+from\b', r'\badapts\b', r'\badaptation\s+of\b']
RULES = {
    'baseline': BASE_CUES,
    'improved': BASE_CUES + EXTRA_CUES,
    'shared_guards': [
        'Reject local negation or hypothetical adaptation statements.',
        'Reject explicit non-novel objects; book alone is insufficient.',
        'Resolve movies by IMDb ID plus title and year in the supplied snapshot.',
        'Resolve works by author, kind and explicit title or scoped source link.',
        'A series redirect requires a specific book title and ordinal context.',
        'Do not merge unknown works by title; retain unresolved matches.',
        'Do not transfer a relative-clause adaptation claim from a remade film to the article movie.',
    ],
}


def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def literal_spans(text, phrase, start=0, end=None):
    # Case-insensitive exact Unicode substrings; preserve original offsets.
    end = len(text) if end is None else end
    return list(re.finditer(r'(?<!\w)'+re.escape(phrase)+r'(?!\w)', text[start:end], re.I))


def contains(text, phrase):
    return bool(literal_spans(text, phrase))


def span(text, start, end, purpose):
    return {'start': start, 'end': end, 'text': text[start:end], 'purpose': purpose}


def validate_document(doc):
    text = doc['text']
    digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
    if digest != doc['text_sha256'] or doc['document_id'] != 'doc:sha256:'+digest:
        raise ValueError('Document text/hash/ID mismatch: '+doc['document_id'])
    previous = 0
    for part in doc['source_passages']:
        start, end = part['local_start'], part['local_end']
        if not (previous <= start < end <= len(text)):
            raise ValueError('Invalid or overlapping source passage offsets.')
        previous = end
    if not doc.get('source_url') or not doc.get('source_revision_url'):
        raise ValueError('Source URL and pinned revision URL are required.')


def extract_candidates(doc, variant):
    """Return cue candidates without using registry entries or selection answers."""
    validate_document(doc)
    if variant not in ('baseline', 'improved'):
        raise ValueError('Unknown rule variant.')
    text = doc['text']
    cue_re = re.compile('|'.join(RULES[variant]), re.I)
    candidates = []
    # Never fabricate a sentence by concatenating separate saved source spans.
    for part_index, part in enumerate(doc['source_passages']):
        start, end = part['local_start'], part['local_end']
        fragment = text[start:end]
        for sentence in re.finditer(r'[^.!?\n]+(?:[.!?]|$)', fragment):
            sentence_start = start+sentence.start()
            sentence_end = start+sentence.end()
            raw_sentence = text[sentence_start:sentence_end]
            leading = len(raw_sentence)-len(raw_sentence.lstrip())
            sentence_start += leading
            sentence_text = text[sentence_start:sentence_end]
            for cue in cue_re.finditer(sentence_text):
                cue_start, cue_end = sentence_start+cue.start(), sentence_start+cue.end()
                object_start = cue_end
                while object_start < sentence_end and text[object_start].isspace():
                    object_start += 1
                object_end = sentence_end
                while object_end > object_start and text[object_end-1] in ' .!?\n':
                    object_end -= 1
                before = text[sentence_start:cue_start]
                subject = re.search(r'\b(It|The film|This film|The movie|This movie)\b', before, re.I)
                title_hits = literal_spans(text, doc.get('movie_title', ''), end=cue_start) if doc.get('movie_title') else []
                if subject:
                    movie_mention = span(text, sentence_start+subject.start(), sentence_start+subject.end(), 'movie_anaphor')
                    origin = 'text_anaphor_with_article_identity'
                elif title_hits:
                    hit = title_hits[0]
                    movie_mention = span(text, hit.start(), hit.end(), 'movie_title')
                    origin = 'title_in_saved_article_context'
                else:
                    movie_mention = {'start': None, 'end': None, 'text': doc.get('movie_title'), 'purpose': 'article_metadata_title'}
                    origin = 'article_metadata_not_a_text_span'
                candidates.append({
                    'candidate_index': len(candidates),
                    'document_id': doc['document_id'], 'relation_type': 'BASED_ON',
                    'movie_mention': movie_mention['text'], 'movie_mention_span': movie_mention,
                    'movie_mention_origin': origin, 'work_mention': text[object_start:object_end],
                    'work_mention_span': span(text, object_start, object_end, 'adaptation_object'),
                    'cue': cue.group(0), 'cue_start': cue_start, 'cue_end': cue_end,
                    'passage_start': sentence_start, 'passage_end': sentence_end,
                    'passage_text': sentence_text, 'source_passage_index': part_index,
                    'source_url': doc['source_url'],
                })
    return candidates


def validate_registry(registry):
    ids = set()
    for work in registry:
        if work['work_id'] in ids:
            raise ValueError('Duplicate work registry ID.')
        ids.add(work['work_id'])
        if work['kind'] != 'novel' or not work['title'] or not work['author']:
            raise ValueError('Registry entries must identify a novel and author.')
        if not work.get('source_identifiers'):
            raise ValueError('Work identities require source identifiers, not titles alone.')
        if any(not x.get('url') or not x.get('scope') for x in work['source_identifiers']):
            raise ValueError('Each source identifier must state its scope.')
    return registry


def check_movie(doc, movies, candidate=None):
    matches = movies.get(doc.get('movie_id'), [])
    if len(matches) != 1:
        return None, 'movie_id_missing_or_not_unique_in_snapshot'
    movie = matches[0]
    if normalized(doc.get('movie_title', '')) != normalized(movie['title']):
        return None, 'movie_title_conflicts_with_id'
    if doc.get('movie_year') != movie['year']:
        return None, 'movie_year_conflicts_with_id'
    if candidate is not None:
        prefix=doc['text'][:candidate['cue_start']]
        year_pattern=re.escape(doc['movie_title'])+r"\s*(?:\((\d{4})\)|\bis\s+(?:an?\s+)?(\d{4})\b)"
        for hit in re.finditer(year_pattern,prefix,re.I):
            year=int(hit.group(1) or hit.group(2))
            if year != movie['year']:
                return None,'explicit_movie_year_conflicts_with_identity'
    return movie['tconst'], None


def work_matches(candidate, doc, registry):
    """Use only the candidate object, scoped links, and a narrow ordinal bridge."""
    text = doc['text']
    obj = candidate['work_mention']
    obj_start, obj_end = candidate['work_mention_span']['start'], candidate['work_mention_span']['end']
    matches = []
    for work in registry:
        aliases = [work['title']]+work.get('aliases', [])
        title_hits = [m for alias in aliases for m in literal_spans(obj, alias)]
        author_hits = literal_spans(obj, work['author'])
        context = []
        bridge = False
        # Explicit first-book/first-novel references across adjacent recorded
        # fragments are allowed; unrestricted article-wide co-occurrence is not.
        if title_hits and not author_hits and re.search(r'\bfirst\s+book\b', obj, re.I):
            index = candidate['source_passage_index']
            if index > 0:
                prev = doc['source_passages'][index-1]
                prior_text = text[prev['local_start']:prev['local_end']]
                prior_author = literal_spans(prior_text, work['author'])
                if re.search(r'\bfirst\s+novel\b', prior_text, re.I) and prior_author:
                    bridge = True
                    context.append(span(text, prev['local_start'], prev['local_end'], 'explicit_first_novel_author_context'))
        novel_signal = bool(re.search(r'\bnovel\b', obj, re.I)) or bridge
        if not novel_signal:
            continue
        object_sources = []
        for link in doc.get('body_links', []):
            anchor = link['anchor_text']
            # Metadata without occurrence offsets cannot safely disambiguate
            # two identical anchors in different parts of the saved document.
            if len(literal_spans(text, anchor)) != 1:
                continue
            if not contains(obj, anchor):
                continue
            for identifier in work['source_identifiers']:
                if link['target_url'] != identifier['url']:
                    continue
                # A page shared by a series cannot identify a particular book
                # without the explicit title and a documented specific-book anchor.
                if identifier['scope'] == 'work':
                    object_sources.append({'url': link['target_url'], 'anchor_text': anchor, 'scope': 'work'})
                elif identifier['scope'] == 'series_page_specific_book' and title_hits and bridge and contains(anchor, work['title']):
                    object_sources.append({'url': link['target_url'], 'anchor_text': anchor, 'scope': identifier['scope']})
        direct = bool(title_hits and (author_hits or bridge))
        linked = bool(object_sources and author_hits)
        if not (direct or linked):
            continue
        for hit in author_hits:
            context.append(span(text, obj_start+hit.start(), obj_start+hit.end(), 'work_author'))
        for hit in title_hits:
            context.append(span(text, obj_start+hit.start(), obj_start+hit.end(), 'work_title'))
        if linked and not title_hits:
            context.append(span(text, obj_start, obj_end, 'linked_novel_description_with_author'))
        matches.append((work, context, object_sources, 'title_author_kind_context' if direct else 'scoped_source_link_author_kind'))
    # Multiple routes to the same persistent ID are not multiple identities.
    return {m[0]['work_id']: m for m in matches}


def resolve_candidate(candidate, doc, registry, movies, run_id):
    record = dict(candidate)
    record.update(movie_id=None, work_id=None, assertion_id=None, run_id=run_id, method='rule',
                  schema_version='1.0.0', context_spans=[], source_revision_url=doc['source_revision_url'],
                  matching_decision={}, review={'status': 'not_human_reviewed', 'reviewer': None})
    before = doc['text'][candidate['passage_start']:candidate['cue_start']]
    obj = candidate['work_mention']
    # Safety guards are identical in both variants and are not the ablation.
    object_negated = bool(re.match(r'(?:(?:the|a|an)\s+)?(?:not|no|neither)\b', obj, re.I))
    negated = object_negated or bool(re.search(r"\b(?:not|never|neither|no)\b[^,;:.!?]{0,65}$", before, re.I))
    uncertain = bool(re.search(r'\b(?:may|might|could|would|rumou?red|planned|proposed)\b[^,;:.!?]{0,90}$', before, re.I))
    non_novel = bool(re.match(r"(?:the\s+|a\s+|an\s+|original\s+|\d{4}\s+)*(?:film|movie|screenplay|television|tv|comic|manga|video\s+game|short\s+story|series)\b", obj, re.I))
    explicit_subject = re.match(r'^(.+?)\s+(?:is|was)\b', before.strip(), re.I)
    subject_problem = False
    if explicit_subject:
        subject = explicit_subject.group(1)
        subject_problem = normalized(subject) not in ['it','the film','this film','the movie','this movie',normalized(doc.get('movie_title',''))]
    if candidate['cue'].casefold()=='adapts' and before.strip():
        subject_problem = normalized(before.strip()) not in ['it','the film','this film','the movie','this movie',normalized(doc.get('movie_title',''))]
    relative_film_clause = bool(re.search(r'\b(?:remake|film|movie)\b[^.!?]*\bwhich\s+(?:is|was)\s*$',before,re.I))
    different_work_reference = bool(re.search(r'\b(?:sequel|prequel)\s+to\b',obj,re.I))
    movie_id, movie_problem = check_movie(doc, movies, candidate)
    record['movie_id'] = movie_id
    if negated or uncertain or non_novel:
        status, reason = 'rejected', 'negated_adaptation' if negated else 'hypothetical_adaptation' if uncertain else 'explicit_non_novel_object'
    elif relative_film_clause:
        record['movie_id'] = None
        status, reason = 'unresolved', 'relative_clause_may_describe_other_film'
    elif subject_problem:
        record['movie_id'] = None
        status, reason = 'unresolved', 'explicit_subject_does_not_match_article_movie'
    elif different_work_reference:
        status, reason = 'unresolved', 'sequel_or_prequel_work_is_not_the_named_original'
    elif movie_problem:
        status, reason = 'unresolved', movie_problem
    elif not obj:
        status, reason = 'unresolved', 'empty_adaptation_object'
    else:
        possible = work_matches(candidate, doc, registry)
        if not possible:
            status, reason = 'unresolved', 'work_identity_or_novel_type_not_supported'
        elif len(possible) > 1:
            status, reason = 'unresolved', 'multiple_supported_work_identities'
            record['matching_decision']['candidate_work_ids'] = sorted(possible)
        else:
            work, context, links, route = next(iter(possible.values()))
            record.update(work_id=work['work_id'], work_title=work['title'], work_author=work['author'],
                          context_spans=context)
            record['matching_decision'] = {'movie': 'exact_tconst_title_year',
                'work': route, 'source_identifiers': links or work['source_identifiers']}
            if record['movie_mention_span']['start'] is not None:
                record['context_spans'].append(record['movie_mention_span'])
            record['assertion_id'] = 'assertion:sha256:'+hashlib.sha256(
                encode([movie_id, 'BASED_ON', work['work_id']]).encode('utf-8')).hexdigest()
            status, reason = 'accepted', 'automatic_rule_and_identity_guards_passed'
    record.update(status=status, decision_reason=reason)
    # Fixed key order follows the schema contract, including explicit nulls.
    id_parts = {k:record[k] for k in ['run_id','document_id','passage_start','passage_end',
        'relation_type','movie_id','work_id','movie_mention','work_mention','candidate_index']}
    record['evidence_id'] = 'evidence:sha256:'+hashlib.sha256(encode(id_parts).encode('utf-8')).hexdigest()
    return record


def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(',', ':'))


def validate_evidence(record, doc):
    text = doc['text']
    if text[record['passage_start']:record['passage_end']] != record['passage_text']:
        raise ValueError('Evidence passage is not an exact saved substring.')
    for part in record['context_spans']+[record['work_mention_span']]:
        if text[part['start']:part['end']] != part['text']:
            raise ValueError('Evidence context/mention offsets do not match text.')
    if record['status']=='accepted' and not all(record.get(k) for k in ['movie_id','work_id','assertion_id']):
        raise ValueError('Accepted candidate has unresolved endpoints.')

