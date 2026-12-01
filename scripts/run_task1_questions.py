"""Run the three formal Task 1 questions against the saved-baseline database."""
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from neo4j import GraphDatabase
from graph_io import ROOT, parser, password, statistics

FILES = [('Q1','q1_dune_cast_and_crew.cypher'),
         ('Q2','q2_dune_shared_people.cypher'),
         ('Q3','q3_javier_bardem_directors.cypher')]


def main():
    p = parser(__doc__)
    p.add_argument('--output-dir',type=Path,default=ROOT/'outputs'/'task1'/'questions')
    args = p.parse_args()
    manifest=json.loads((ROOT/'outputs'/'task1'/'baseline_manifest.json').read_text())
    report={'run_at_utc':datetime.now(timezone.utc).isoformat(),'database':args.database,
            'scope':'Saved Task 1 baseline; IMDb principal credits only; Q3 years 2020-2025',
            'task2_status':'Q4 and Q5 require text extraction and are not executed here.',
            'questions':[]}
    args.output_dir.mkdir(parents=True,exist_ok=True)
    with GraphDatabase.driver(args.uri,auth=(args.user,password())) as driver:
        with driver.session(database=args.database) as session:
            report['graph_counts']=statistics(session)
            if report['graph_counts'] != manifest['counts']:
                raise ValueError('Graph counts differ from the saved Task 1 baseline.')
            for qid,filename in FILES:
                query=(ROOT/'queries'/filename).read_text(encoding='utf-8')
                rows=session.execute_read(lambda tx: tx.run(query).data())
                if not rows:
                    raise ValueError(qid+': no results; check the selected database and anchor IDs.')
                target=args.output_dir/(qid.lower()+'_results.csv')
                with target.open('w',encoding='utf-8',newline='') as stream:
                    writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
                    writer.writeheader()
                    for row in rows:
                        writer.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})
                report['questions'].append({'question_id':qid,'query_file':'queries/'+filename,
                                            'row_count':len(rows),'results':rows})
                print(qid,'rows',len(rows),flush=True)
    (args.output_dir/'question_results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print('TASK1_QUESTIONS_COMPLETE',flush=True)


if __name__=='__main__':
    main()
