"""Build a traceable 30-fact review worksheet; does not claim human approval."""
import csv,json
from datetime import datetime,timezone
from neo4j import GraphDatabase
from graph_io import ROOT,parser,password
from check_graph import number
MOVIES=['tt1160419','tt15239678','tt6571548','tt7846844','tt14138650']
PEOPLE=['nm0898288','nm0000849','nm3154303','nm3918035','nm0378541']

def main():
    p=parser(__doc__)
    args=p.parse_args()
    out=ROOT/'outputs/task1/checks'
    out.mkdir(parents=True,exist_ok=True)
    facts=[]
    def add(kind,key,prop,source,graph,file,line,note):
        facts.append(dict(sample_id=f'S{len(facts)+1:02}',kind=kind,record_id=key,property=prop,
            source_file=file,source_record=line,source_value=json.dumps(source,ensure_ascii=False),
            graph_value=json.dumps(graph,ensure_ascii=False),consistent=source==graph,
            notes=note,comparison_method='source CSV versus read-only Cypher',
            human_review_status='PENDING',human_reviewer='',human_reviewed_at='',human_notes=''))
    with GraphDatabase.driver(args.uri,auth=(args.user,password())) as driver:
        with driver.session(database=args.database) as s:
            for filename,ids,label,idfield,props in [
                ('movies_nodes.csv',MOVIES,'Movie','tconst',[('primaryTitle','title'),('startYear','year')]),
                ('persons_nodes.csv',PEOPLE,'Person','nconst',[('primaryName','name'),('birthYear','birthYear')])]:
                selected={}
                with (ROOT/filename).open(encoding='utf-8-sig',newline='') as f:
                    for line,r in enumerate(csv.DictReader(f),2):
                        if r[idfield] in ids:
                            selected[r[idfield]]=(line,r)
                for identity in ids:
                    line,r=selected[identity]
                    nodes=s.run(f'MATCH (n:{label} {{{idfield}:$id}}) RETURN properties(n) AS n',id=identity).data()
                    for sourceprop,graphprop in props:
                        value=number(r[sourceprop]) if graphprop in ['year','birthYear'] else r[sourceprop]
                        actual=nodes[0]['n'].get(graphprop) if len(nodes)==1 else [x['n'] for x in nodes]
                        add(label,identity,graphprop,value,actual,filename,line,
                            'Dataset year, not streaming-release year.' if identity=='tt14138650' and graphprop=='year' else
                            'Normalize numeric CSV year to an integer; blank optional year becomes null.' if graphprop in ['year','birthYear'] else
                            'Exact stored Unicode text; principal dataset snapshot.')
            edges={}
            with (ROOT/'movie_person_edges.csv').open(encoding='utf-8-sig',newline='') as f:
                for line,r in enumerate(csv.DictReader(f),2):
                    if r['tconst'] in MOVIES:
                        group='acting' if r['category'] in ['actor','actress'] else r['category']
                        if group in ['acting','director']:
                            edges.setdefault((r['tconst'],group),(line,r))
            for movie in MOVIES:
                for group in ['acting','director']:
                    line,r=edges[(movie,group)]
                    actual=s.run('MATCH (:Person {nconst:$person})-[r:PARTICIPATED_IN]->(:Movie {tconst:$movie}) RETURN r.role AS role ORDER BY role',
                        person=r['nconst'],movie=movie).value('role')
                    expected=r['category']
                    add('PARTICIPATED_IN',r['nconst']+' -> '+movie,'role',expected,
                        expected if actual.count(expected)==1 else actual,'movie_person_edges.csv',line,
                        'Check Person -> Movie direction and exact role; other roles on the same pair are permitted.')
    assert len(facts)==30
    path=out/'manual_review_worksheet.csv'
    # Preserve actual reviewer decisions if this evidence-generation script is rerun.
    if path.exists():
        previous={r['sample_id']:r for r in csv.DictReader(path.open(encoding='utf-8-sig',newline=''))}
        for r in facts:
            old=previous.get(r['sample_id'],{})
            if all(r[k]==old.get(k) for k in ['record_id','property','source_value','graph_value']):
                for k in ['human_review_status','human_reviewer','human_reviewed_at','human_notes']:
                    r[k]=old.get(k,r[k])
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(facts[0]));w.writeheader();w.writerows(facts)
    metadata=dict(generated_at_utc=datetime.now(timezone.utc).isoformat(),database=args.database,
        sample_design='Purposive development check: five pilot films, five anchor people, ten principal participation facts. Not a random accuracy estimate or held-out evaluation.',
        rows=len(facts),automatic_agreements=sum(r['consistent'] for r in facts),
        human_review_complete=all(r['human_review_status']=='APPROVED' and r['human_reviewer'] and r['human_reviewed_at'] for r in facts),
        provenance='Original project CSV record numbers (header is record 1); database values queried independently.',
        limitation='An assistant-generated comparison worksheet is not completed human annotation.')
    (out/'manual_review_metadata.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(metadata,indent=2))
    for r in facts:
        print(r['sample_id'],r['record_id'],r['property'],r['source_value'],r['graph_value'],r['consistent'])

if __name__=='__main__':
    main()


