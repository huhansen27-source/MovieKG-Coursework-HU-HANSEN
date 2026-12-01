"""Validate archived development facts and import them idempotently into the existing graph."""
import csv,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
from neo4j import GraphDatabase
from graph_io import ROOT,parser,password,statistics
from validate_text_extraction_run import validate

DEFAULT_RUN=ROOT/'outputs/task2/development_expanded/runs/20261023T214715Z_e16c7667_improved'
DEFAULT_BUNDLE=ROOT/'outputs/task2/enrichment/prepared'
def read(p):
    return [json.loads(x) for x in p.read_text(encoding='utf-8-sig').splitlines() if x.strip()]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def assertion(movie,work):
    return 'assertion:sha256:'+hashlib.sha256(json.dumps([movie,'BASED_ON',work],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def prepare(run=DEFAULT_RUN,out=DEFAULT_BUNDLE):
    validation=validate(run)
    docs=read(run/'input_documents.jsonl');registry=read(run/'input_work_registry.jsonl')
    docmap={d['document_id']:d for d in docs};works={w['work_id']:w for w in registry}
    evidence=read(run/'evidence.jsonl');accepted=[e for e in evidence if e['status']=='accepted']
    assert accepted and all(d['split']=='development' for d in docs)
    used=set()
    for e in accepted:
        d=docmap[e['document_id']];w=works[e['work_id']]
        assert e['assertion_id']==assertion(e['movie_id'],e['work_id'])
        assert e['movie_id']==d['movie_id'] and w['kind']=='novel'
        assert e['work_title']==w['title'] and e['work_author']==w['author']
        assert hashlib.sha256(d['text'].encode()).hexdigest()==d['text_sha256']
        assert e['source_revision_url']==d['source_revision_url']
        assert e['matching_decision']['movie']=='exact_tconst_title_year'
        assert e['matching_decision']['work'] in ['title_author_kind_context','scoped_source_link_author_kind']
        assert w['author'].casefold() in d['text'].casefold()
        assert e['matching_decision']['source_identifiers']
        used.add(e['work_id'])
    selected=[works[k] for k in sorted(used)]
    movieids={e['movie_id'] for e in accepted}
    with (ROOT/'outputs/task1/movies_nodes.csv').open(encoding='utf-8-sig',newline='') as f:
        movies=[r for r in csv.DictReader(f) if r['tconst'] in movieids]
    assert len(movies)==len(movieids)
    for d in docs:
        if d['movie_id'] in movieids:
            m=next(m for m in movies if m['tconst']==d['movie_id'])
            assert m['title']==d['movie_title'] and int(float(m['year']))==d['movie_year']
    existing=out/'manifest.json'
    if existing.exists():
        return load_bundle(out)
    out.mkdir(parents=True,exist_ok=True)
    files={'evidence.jsonl':accepted,'works.jsonl':selected,'documents.jsonl':[d for d in docs if d['movie_id'] in movieids],
           'movie_identities.jsonl':movies,'all_candidate_decisions.jsonl':evidence}
    for name,rows in files.items():
        (out/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    manifest={'prepared_at_utc':datetime.now(timezone.utc).isoformat(),'source_run_id':validation['run_id'],
              'source_run_directory':str(run.relative_to(ROOT)).replace('\\','/'),'source_evidence_sha256':digest(run/'evidence.jsonl'),
              'source_replay_validation':validation,'facts':len(accepted),'works':len(selected),'movies':len(movies),
              'review_basis':'Automatic guards, exact archived replay and assistant source inspection; not human gold approval.',
              'span_caveats':'Rebecca and News of the World object spans extend into cast clauses. Underlying full passages explicitly support the resolved novel adaptation; raw spans are retained without correction.',
              'hashes':{name:digest(out/name) for name in files}}
    dump(out/'manifest.json',manifest)
    return load_bundle(out)
def load_bundle(out):
    meta=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    for name,h in meta['hashes'].items():
        if digest(out/name)!=h:raise ValueError('Prepared bundle hash mismatch: '+name)
    return {'manifest':meta,'evidence':read(out/'evidence.jsonl'),'works':read(out/'works.jsonl'),
            'documents':read(out/'documents.jsonl'),'movies':read(out/'movie_identities.jsonl')}
def counts(s):
    return {**statistics(s),'Work':s.run('MATCH (w:Work) RETURN count(w) AS n').single()['n'],
            'BASED_ON':s.run('MATCH ()-[r:BASED_ON]->() RETURN count(r) AS n').single()['n']}
def apply_bundle(s,b):
    before=counts(s)
    s.run('CREATE CONSTRAINT work_work_id IF NOT EXISTS FOR (w:Work) REQUIRE w.work_id IS UNIQUE').consume()
    def write(tx):
        for m in b['movies']:
            found=tx.run('MATCH (m:Movie {tconst:$id}) RETURN m.title AS title,m.year AS year',id=m['tconst']).data()
            if len(found)!=1 or found[0]['title']!=m['title'] or found[0]['year']!=int(float(m['year'])):
                raise ValueError('Live movie identity mismatch: '+m['tconst'])
        for w in b['works']:
            found=tx.run('MATCH (w:Work {work_id:$id}) RETURN properties(w) AS w',id=w['work_id']).data()
            if found and any(found[0]['w'].get(k)!=w[k] for k in ['title','author','kind']):
                raise ValueError('Conflicting Work identity: '+w['work_id'])
        for e in b['evidence']:
            found=tx.run('MATCH (:Movie {tconst:$m})-[r:BASED_ON]->(:Work {work_id:$w}) RETURN properties(r) AS r',m=e['movie_id'],w=e['work_id']).data()
            if len(found)>1:raise ValueError('Duplicate BASED_ON pair')
            if found and (found[0]['r'].get('assertion_id')!=e['assertion_id'] or found[0]['r'].get('status')!='accepted'):
                raise ValueError('Conflicting existing assertion')
        counters={'nodes_created':0,'relationships_created':0}
        for w in b['works']:
            c=tx.run('MERGE (w:Work {work_id:$id}) ON CREATE SET w.title=$title,w.author=$author,w.kind=$kind,w.aliases=$aliases',id=w['work_id'],title=w['title'],author=w['author'],kind=w['kind'],aliases=w.get('aliases',[])).consume().counters
            counters['nodes_created']+=c.nodes_created
        for e in b['evidence']:
            c=tx.run("""MATCH (m:Movie {tconst:$movie}),(w:Work {work_id:$work})
MERGE (m)-[r:BASED_ON]->(w)
ON CREATE SET r.assertion_id=$assertion,r.status='accepted',r.schema_version='1.0.0',r.evidence_id=$evidence,r.evidence_ids=[]
SET r.evidence_ids=CASE WHEN $evidence IN coalesce(r.evidence_ids,[]) THEN r.evidence_ids ELSE coalesce(r.evidence_ids,[])+[$evidence] END""",
            movie=e['movie_id'],work=e['work_id'],assertion=e['assertion_id'],evidence=e['evidence_id']).consume().counters
            counters['relationships_created']+=c.relationships_created
        return counters
    counters=s.execute_write(write)
    after=counts(s)
    assert all(before[k]==after[k] for k in ['Movie','Person','PARTICIPATED_IN'])
    return {'before':before,'after':after,'counters':counters}
def check_export(s,b,out):
    out.mkdir(parents=True,exist_ok=True)
    nodes=s.run('MATCH (w:Work) RETURN properties(w) AS properties ORDER BY w.work_id').data()
    edges=s.run('MATCH (m)-[r:BASED_ON]->(w) RETURN labels(m) AS from_labels,m.tconst AS movie_id,labels(w) AS to_labels,w.work_id AS work_id,properties(r) AS properties ORDER BY movie_id,work_id').data()
    lookup={e['evidence_id']:e for e in b['evidence']};seen=set()
    for row in edges:
        pair=(row['movie_id'],row['work_id']);p=row['properties']
        assert pair not in seen;seen.add(pair)
        assert row['from_labels']==['Movie'] and row['to_labels']==['Work']
        assert p['status']=='accepted' and p['schema_version']=='1.0.0'
        assert p['assertion_id']==assertion(*pair)
        assert p['evidence_id'] in p['evidence_ids'] and len(set(p['evidence_ids']))==len(p['evidence_ids'])
        for eid in p['evidence_ids']:
            e=lookup[eid];assert (e['movie_id'],e['work_id'])==pair and e['status']=='accepted'
    assert seen=={(e['movie_id'],e['work_id']) for e in b['evidence']}
    assert {n['properties']['work_id'] for n in nodes}=={w['work_id'] for w in b['works']}
    assert len(nodes)==len(b['works'])
    for n in nodes:
        w=n['properties'];assert all(w.get(k) for k in ['work_id','title','author','kind']) and w['kind']=='novel'
    dump(out/'work_nodes.json',nodes);dump(out/'based_on_edges.json',edges)
    report={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'passed':True,'counts':counts(s),
            'unique_pairs':len(seen),'evidence_ids_valid':True,'required_properties_valid':True,
            'all_new_nodes_connected':True,'task1_source_quality_exceptions':'Unchanged; see Task 1 audit.'}
    dump(out/'graph_check.json',report)
    return report
def main():
    p=parser(__doc__);p.add_argument('--apply',action='store_true');p.add_argument('--bundle-dir',type=Path,default=DEFAULT_BUNDLE);p.add_argument('--report-dir',type=Path,default=ROOT/'outputs/task2/enrichment/import')
    a=p.parse_args();b=prepare(out=a.bundle_dir)
    print('PREPARED',b['manifest']['facts'],'facts;',b['manifest']['works'],'works')
    if a.apply:
        from local_graph_network import install
        install(a.uri)
        with GraphDatabase.driver(a.uri,auth=(a.user,password()),connection_timeout=10,telemetry_disabled=True) as driver:
            with driver.session(database=a.database) as s:
                report=apply_bundle(s,b);a.report_dir.mkdir(parents=True,exist_ok=True)
                dump(a.report_dir/'import_report.json',report);check_export(s,b,a.report_dir)
        print('ENRICHMENT_IMPORTED_AND_CHECKED')
if __name__=='__main__':main()

