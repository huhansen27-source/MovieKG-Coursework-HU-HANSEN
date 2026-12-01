"""Collect structurally selected Wikipedia body paragraphs for Step 9.

No extraction cue, prediction or reference label is used to select passages.
Development and final-evaluation film identities are fixed before collection.
"""
import argparse,csv,hashlib,json,re,time
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode,urljoin
from urllib.request import Request,urlopen
from graph_io import ROOT

DEVELOPMENT=[
 ('tt9214832','Emma_(2020_film)'),('tt2235695','Rebecca_(2020_film)'),
 ('tt6878306','News_of_the_World_(film)'),('tt4244994','The_Last_Duel_(2021_film)'),
 ('tt9243804','The_Green_Knight_(film)'),('tt9288822','The_Wonder_(film)'),
 ('tt9411972','Where_the_Crawdads_Sing_(film)'),('tt7405458','A_Man_Called_Otto'),
 ('tt1016150','All_Quiet_on_the_Western_Front_(2022_film)'),('tt15679400','Knock_at_the_Cabin')]
EVALUATION=[
 ('tt13456318','Persuasion_(2022_film)'),('tt7657566','Death_on_the_Nile_(2022_film)'),
 ('tt22687790','A_Haunting_in_Venice'),('tt10545296','The_Hunger_Games:_The_Ballad_of_Songbirds_&_Snakes'),
 ('tt6166392','Wonka_(film)'),('tt1051906','The_Invisible_Man_(2020_film)'),
 ('tt7504726','The_Call_of_the_Wild_(2020_film)'),('tt2702920','The_Secret_Garden_(2020_film)'),
 ('tt0805647','The_Witches_(2020_film)'),('tt3089630','Artemis_Fowl_(film)')]
VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}

class Node:
    def __init__(self,tag='',attrs=None,parent=None):
        self.tag,self.attrs,self.parent,self.children=tag,dict(attrs or []),parent,[]
    def walk(self):
        yield self
        for x in self.children:
            if isinstance(x,Node):yield from x.walk()
    def text(self):
        if self.tag in ['sup','style','script'] or 'mw-editsection' in self.attrs.get('class',''):
            return ''
        return ''.join(x.text() if isinstance(x,Node) else x for x in self.children)

class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.root=Node('root');self.stack=[self.root]
    def handle_starttag(self,tag,attrs):
        node=Node(tag,attrs,self.stack[-1]);self.stack[-1].children.append(node)
        if tag not in VOID:self.stack.append(node)
    def handle_startendtag(self,tag,attrs):
        self.stack[-1].children.append(Node(tag,attrs,self.stack[-1]))
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:
                self.stack=self.stack[:i];break
    def handle_data(self,data):self.stack[-1].children.append(data)

def normalized(text):return re.sub(r'\s+',' ',text).strip()
def dump(path,value):path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def paragraphs(html,base):
    parser=Tree();parser.feed(html)
    section='Lead';section2='Lead';items=[]
    for node in parser.root.walk():
        if node.tag=='h2':
            section2=normalized(node.text());section=section2
        elif node.tag=='h3':
            section=section2+' / '+normalized(node.text())
        if node.tag!='p':continue
        ancestor=node.parent;excluded=False
        while ancestor:
            if ancestor.tag in ['table','ul','ol','dl','blockquote','figure'] or any(
                c in ancestor.attrs.get('class','').split() for c in ['hatnote','navbox','metadata','reflist','shortdescription']):
                excluded=True;break
            ancestor=ancestor.parent
        text=normalized(node.text())
        if excluded or not (20<=len(text.split())<=250):continue
        # Do not reuse long quoted third-party material as article prose.
        quotes=re.findall(r'[\u201c"]([^\u201d"]+)[\u201d"]',text)
        if any(len(q.split())>25 for q in quotes):continue
        links=[]
        for a in node.walk():
            if a.tag=='a' and a.attrs.get('href') and a.text().strip():
                if normalized(a.text()) not in text:continue
                href=urljoin(base,a.attrs['href']).split('#')[0]
                if '/wiki/' in href and ':' not in href.split('/wiki/',1)[1].split('(')[0]:
                    links.append(dict(anchor_text=normalized(a.text()),target_url=href,
                        observed_target_title=a.attrs.get('title',normalized(a.text()))))
        items.append(dict(section=section,text=text,body_links=links,eligible_paragraph_index=len(items)))
    return items

def select(items,split):
    lead=next((p for p in items if p['section']=='Lead'),None)
    if not lead:raise ValueError('No eligible body lead paragraph.')
    if split=='development':return [lead]
    chosen=[lead]
    for category in ['Plot','Production']:
        p=next((p for p in items if p not in chosen and category.casefold() in p['section'].casefold()),None)
        if p:chosen.append(p)
    for p in items:
        if len(chosen)==3:break
        if p not in chosen and not any(x in p['section'].casefold() for x in ['reference','external link','cast']):
            chosen.append(p)
    if len(chosen)!=3:raise ValueError('Cannot obtain three complete structurally selected paragraphs.')
    return chosen

def movie_rows():
    with (ROOT/'movies_nodes.csv').open(encoding='utf-8-sig',newline='') as f:
        return {r['tconst']:r for r in csv.DictReader(f)}

def initialize():
    out=ROOT/'data/raw/expanded';out.mkdir(parents=True,exist_ok=True)
    plan=out/'collection_plan.json'
    if plan.exists():return json.loads(plan.read_text(encoding='utf-8'))
    movies=movie_rows()
    choices={split:[dict(movie_id=i,wikipedia_page=p,movie_title=movies[i]['primaryTitle'],
        movie_year=int(float(movies[i]['startYear']))) for i,p in pairs]
        for split,pairs in [('development',DEVELOPMENT),('evaluation',EVALUATION)]}
    assert not ({x[0] for x in DEVELOPMENT}&{x[0] for x in EVALUATION})
    document=dict(created_at_utc=datetime.now(timezone.utc).isoformat(),status='proposed_pending_instructor_confirmation',
        total_films=25,development_films=15,evaluation_films=10,evaluation_passages=30,
        existing_pilot_films=5,choices=choices,
        passage_selection='Complete rendered body paragraphs only, 20-250 words, excluding infoboxes, lists, quote blocks and long embedded quotations. Development: first eligible lead. Evaluation: first eligible lead, first Plot, first Production; if a named section is absent, next eligible non-reference/non-cast body paragraph. No cue-based selection or truncation.',
        sampling='Purposive film-level split; not a random estimate of all film texts.',
        independence='No film/article overlap. Final method and registry freeze required before evaluation collection; human labels must not modify frozen predictions.',
        initial_code_hashes={n:sha(ROOT/'scripts'/n) for n in ['text_extraction.py','run_text_extraction.py']})
    dump(plan,document);return document

def fetch(page):
    url='https://en.wikipedia.org/w/api.php?'+urlencode(dict(action='parse',page=page.replace('_',' '),
        prop='text|revid|displaytitle',format='json',formatversion=2,redirects=1))
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':'MovieKGCoursework/1.0 academic corpus collection'}),timeout=35) as r:
                payload=r.read()
            data=json.loads(payload)
            if 'error' in data:raise ValueError(data['error'])
            return data['parse'],hashlib.sha256(payload).hexdigest()
        except Exception:
            if attempt==2:raise
            time.sleep(2*(attempt+1))

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--split',choices=['development','evaluation','plan'],required=True)
    args=p.parse_args();plan=initialize()
    if args.split=='plan':
        print(json.dumps(plan,indent=2));return
    out=ROOT/'data/raw/expanded';target=out/(args.split+'.jsonl')
    if target.exists():raise SystemExit('Split already saved; preserve its source revisions.')
    if args.split=='evaluation' and not (ROOT/'outputs/task2/evaluation/freeze.json').exists():
        raise SystemExit('Freeze evaluation methods/registry before collecting held-out text.')
    texts=out/'texts';texts.mkdir(exist_ok=True)
    documents=[]
    for choice in plan['choices'][args.split]:
        data,response_hash=fetch(choice['wikipedia_page'])
        page=data['title'];revision=str(data['revid'])
        source='https://en.wikipedia.org/wiki/'+page.replace(' ','_')
        html=data['text']
        ids=sorted(set(re.findall(r'imdb\.com/title/(tt\d+)',html)))
        if choice['movie_id'] not in ids:
            raise ValueError('Selected IMDb ID not found in source external links: '+choice['movie_id'])
        selected=select(paragraphs(html,source),args.split)
        for index,part in enumerate(selected,1):
            text=part['text']+'\n';digest=hashlib.sha256(text.encode('utf-8')).hexdigest()
            local=texts/(choice['movie_id']+'_'+str(index)+'.txt')
            if local.exists():raise ValueError('Refusing to overwrite a prior source passage.')
            local.write_bytes(text.encode('utf-8'))
            retrieved=datetime.now(timezone.utc).isoformat()
            doc=dict(document_id='doc:sha256:'+digest,movie_id=choice['movie_id'],movie_title=choice['movie_title'],
                movie_year=choice['movie_year'],title=page,publisher='Wikipedia',attribution='Wikipedia contributors',
                source_url=source,source_revision_id=revision,
                source_revision_url='https://en.wikipedia.org/w/index.php?'+urlencode(dict(title=page,oldid=revision)),
                retrieved_at_utc=retrieved,retrieved_at=retrieved[:10],text_sha256=digest,text=text,
                local_text_path=local.relative_to(ROOT).as_posix(),split=args.split,language='en',
                source_passages=[dict(section=part['section'],source_locator='eligible rendered body paragraph '+str(part['eligible_paragraph_index']),
                    local_start=0,local_end=len(part['text']))],body_links=part['body_links'],
                content_scope='one_complete_rendered_body_paragraph',
                selection_policy=plan['passage_selection'],source_api_response_sha256=response_hash,observed_imdb_ids=ids,
                license='CC-BY-SA-4.0',license_url='https://creativecommons.org/licenses/by-sa/4.0/',
                access_notes='Public Wikipedia API, no sign-in or bypass. Article body paragraph, not an infobox.',
                changes='Rendered text extraction; removed citation superscripts/edit controls, normalized whitespace, stripped HTML formatting; no sentence rewriting or generated facts.')
            documents.append(doc)
            local.with_suffix('.source.json').write_text(json.dumps(doc,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(args.split,choice['movie_id'],page,'paragraphs',len(selected),flush=True)
    assert len({d['document_id'] for d in documents})==len(documents)
    target.write_text(''.join(json.dumps(d,ensure_ascii=False)+'\n' for d in documents),encoding='utf-8')
    attribution=['# Expanded Corpus Attribution','',
        'Selected rendered article-body paragraphs by Wikipedia contributors. Each excerpt is available under CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/.',
        'Changes: citation superscripts and HTML formatting removed; whitespace normalized; complete paragraphs retained without factual rewriting. No third-party block quotations selected.','']
    for path in [out/'development.jsonl',out/'evaluation.jsonl']:
        if path.exists():
            for d in [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x]:
                attribution.append('- '+d['document_id']+' | '+d['title']+' | '+d['source_revision_url']+' | retrieved '+d['retrieved_at_utc'])
    (out/'ATTRIBUTION.md').write_text('\n'.join(attribution)+'\n',encoding='utf-8')
    print('SAVED',len(documents),'complete paragraph documents',flush=True)
if __name__=='__main__':main()

