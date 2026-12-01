"""Verify Q1–Q3 against independent joins of the original source CSVs."""


import csv,json
from datetime import datetime,timezone
from graph_io import ROOT


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)


def main():

    out=ROOT/'outputs/task1/questions'
    q1=list(read(out/'q1_results.csv'));q2=list(read(out/'q2_results.csv'));q3=list(read(out/'q3_results.csv'))


    roles={'tt1160419':{},'tt15239678':{}}
    bardem=set();directors={}
    for r in read(ROOT/'movie_person_edges.csv'):
        movie,person,role=r['tconst'],r['nconst'],r['category']
        if movie in roles:
            roles[movie].setdefault(person,set()).add(role)
        if person=='nm0000849' and role in ('actor','actress'):
            bardem.add(movie)
        if role=='director':
            directors.setdefault(movie,set()).add(person)


    movie_values={r['tconst']:r for r in read(ROOT/'movies_nodes.csv') if r['tconst'] in bardem|set(roles)}
    expected1={(person,role) for person,rs in roles['tt1160419'].items() for role in rs if role in ('actor','actress','director','writer')}
    shared=set(roles['tt1160419'])&set(roles['tt15239678'])
    expected3={(director,movie) for movie in bardem if 2020<=int(float(movie_values[movie]['startYear']))<=2025
        for director in directors.get(movie,set()) if director!='nm0000849'}
    needed={r['person_id'] for r in q1+q2}|{r['director_id'] for r in q3}|{'nm0000849'}
    names={r['nconst']:r['primaryName'] for r in read(ROOT/'persons_nodes.csv') if r['nconst'] in needed}


    checks={
      'q1_role_records_match_source':{(r['person_id'],r['role']) for r in q1}==expected1 and len(q1)==len(expected1),
      'q2_people_match_source':{r['person_id'] for r in q2}==shared and len(q2)==len(shared),
      'q2_both_role_lists_match_source':all(set(json.loads(r['first_movie_roles']))==roles['tt1160419'][r['person_id']] and set(json.loads(r['second_movie_roles']))==roles['tt15239678'][r['person_id']] for r in q2),
      'q3_director_movie_pairs_match_source':{(r['director_id'],r['movie_id']) for r in q3}==expected3 and len(q3)==len(expected3),
      'all_movie_metadata_match_source':all(r['movie_title']==movie_values[r['movie_id']]['primaryTitle'] and int(r['year'])==int(float(movie_values[r['movie_id']]['startYear'])) for r in q1+q3),
      'q2_anchor_movies_correct':all(r['first_movie_id']=='tt1160419' and r['second_movie_id']=='tt15239678' and r['first_movie']==movie_values['tt1160419']['primaryTitle'] and r['second_movie']==movie_values['tt15239678']['primaryTitle'] for r in q2),
      'person_names_match_source':all(r['person_name']==names[r['person_id']] for r in q1+q2) and all(r['director_name']==names[r['director_id']] and r['actor_id']=='nm0000849' and r['actor_name']==names['nm0000849'] for r in q3)}


    report=dict(checked_at_utc=datetime.now(timezone.utc).isoformat(),
      method='Independent set joins over original project CSVs, not Cypher execution. Automated consistency checks, not human reference annotations.',
      checks=checks,counts=dict(q1_rows=len(q1),q1_people=len({r['person_id'] for r in q1}),q2_shared_people=len(q2),
      q3_rows=len(q3),q3_films=len({r['movie_id'] for r in q3}),q3_directors=len({r['director_id'] for r in q3})),passed=all(checks.values()))
    (out/'source_csv_question_checks.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))
    if not report['passed']:raise SystemExit(1)


if __name__=='__main__':main()
