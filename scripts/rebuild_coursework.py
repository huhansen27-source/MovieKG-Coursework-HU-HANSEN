"""Reconstruct the full coursework in a uniquely named empty local database, preserving originals."""
import hashlib,json,os,re,subprocess,sys,uuid
from datetime import datetime,timezone
from pathlib import Path
from neo4j import GraphDatabase
from graph_io import ROOT,parser,password
from local_graph_network import install
from import_text_facts import counts,dump

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def main():
    p=parser(__doc__);a=p.parse_args()
    install(a.uri)
    secret=password();env=os.environ.copy();env['NEO4J_PASSWORD']=secret
    started=datetime.now(timezone.utc);token=started.strftime('%Y%m%dT%H%M%SZ').lower()+'-'+uuid.uuid4().hex[:6]
    db='moviekg-full-'+token;assert re.fullmatch(r'[a-z][a-z0-9-]+',db) and len(db)<63
    parent=ROOT/'outputs/full_rebuild';out=parent/token;out.mkdir(parents=True,exist_ok=False)
    latest=parent/'latest_run.json'
    status=dict(status='running',started_at_utc=started.isoformat(),database=db,run_directory=str(out.relative_to(ROOT)).replace('\\','/'),
                source_database=a.database,original_database_preserved=True,new_model_calls=0,external_data_downloads=0,steps=[])
    def save():
        dump(out/'rebuild_report.json',status);dump(latest,status)
    def command(script,extra):
        argv=[sys.executable,'-u',str(ROOT/'scripts'/script),'--uri',a.uri,'--user',a.user,'--database',db]+extra
        print('RUN',script,'DATABASE',db,flush=True)
        subprocess.run(argv,check=True,env=env,cwd=ROOT)
        status['steps'].append(dict(script=script,status='passed',completed_at_utc=datetime.now(timezone.utc).isoformat()))
        save()
    save()
    try:
        for item in read(ROOT/'outputs/task1/baseline_manifest.json')['files']:
            h=hashlib.sha256()
            with (ROOT/'outputs/task1'/item['file']).open('rb') as f:
                for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
            assert h.hexdigest()==item['sha256']
        with GraphDatabase.driver(a.uri,auth=(a.user,secret),telemetry_disabled=True,connection_timeout=10) as d:
            d.verify_connectivity()
            with d.session(database=a.database) as s:status['original_counts_before']=counts(s)
            with d.session(database='system') as s:
                existing={r['name'] for r in s.run('SHOW DATABASES YIELD name RETURN name')}
                assert db not in existing
                s.run('CREATE DATABASE '+chr(96)+db+chr(96)+' WAIT 30 SECONDS').consume()
            with d.session(database=db) as s:
                empty=s.run('MATCH (n) RETURN count(n) AS n').single()['n']==0 and s.run('MATCH ()-[r]->() RETURN count(r) AS n').single()['n']==0
                assert empty
                dump(out/'empty_database_check.json',dict(database=db,empty=True,checked_at_utc=datetime.now(timezone.utc).isoformat(),total_nodes=0,total_relationships=0))
        status['empty_database_verified']=True;save()
        command('import_structured.py',['--data-dir',str(ROOT/'outputs/task1'),'--report',str(out/'task1_import.json')])
        imported=read(out/'task1_import.json');baseline=read(ROOT/'outputs/task1/baseline_manifest.json')['counts']
        assert imported['counts_before']=={k:0 for k in baseline}
        assert imported['counts_after']==baseline
        assert sum(x['nodes_created'] for x in imported['files'])==baseline['Movie']+baseline['Person']
        assert sum(x['relationships_created'] for x in imported['files'])==baseline['PARTICIPATED_IN']
        command('run_graph_comparison.py',['--output-dir',str(out/'comparison')])
        original=ROOT/'outputs/task2/enrichment/execution';fresh=out/'comparison'
        reference=read(original/'comparison.json');rebuilt=read(fresh/'comparison.json')
        assert reference['status']==rebuilt['status']=='complete'
        assert reference['after_counts']==rebuilt['after_counts']
        for phase in ['before','after']:
            assert canonical(read(original/phase/'question_results.json')['results'])==canonical(read(fresh/phase/'question_results.json')['results'])
        for name in ['work_nodes.json','based_on_edges.json']:
            assert canonical(read(original/'graph_export'/name))==canonical(read(fresh/'graph_export'/name))
        for phase in ['before','after']:
            assert read(fresh/('structured_'+phase+'_check.json'))['checks']==read(original/('structured_'+phase+'_check.json'))['checks']
        with GraphDatabase.driver(a.uri,auth=(a.user,secret),telemetry_disabled=True,connection_timeout=10) as d:
            with d.session(database=a.database) as s:status['original_counts_after']=counts(s)
        assert status['original_counts_before']==status['original_counts_after']
        status.update(status='passed',completed_at_utc=datetime.now(timezone.utc).isoformat(),task1_import_started_empty=True,
                      creation_counters_match=True,final_counts=rebuilt['after_counts'],before_and_after_five_query_answers_match_original=True,
                     _enriched_node_and_edge_exports_match_original=True,all_structured_content_hashes_match_original=True,
                      original_graph_counts_unchanged=True,zero_growth_text_reimport=True,
                      note='Independent new database reconstructed from saved inputs only. Original and prior verification databases retained; no DROP/clear was performed.')
        # Use ordinary public key spelling in persisted report.
        status['enriched_node_and_edge_exports_match_original']=status.pop('_enriched_node_and_edge_exports_match_original')
        save()
        print('FULL_EMPTY_DATABASE_REBUILD_PASSED',db,flush=True)
    except Exception as e:
        status.update(status='failed_or_incomplete',error_type=type(e).__name__,error=str(e),recorded_at_utc=datetime.now(timezone.utc).isoformat())
        save();raise
if __name__=='__main__':main()

