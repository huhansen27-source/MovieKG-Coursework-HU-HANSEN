"""Run and export the fixed coursework questions and optional 50-film corpus queries."""


import csv
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, DriverError, Neo4jError

from graph_io import ROOT, parser, password
from local_graph_network import install


FORMAL = {
    'q1': ('q1_dune_cast_and_crew.cypher', 'Actors, directors and writers of Dune: Part One'),
    'q2': ('q2_dune_shared_people.cypher', 'Shared cast and crew of the two Dune films'),
    'q3': ('q3_javier_bardem_directors.cypher', 'Javier Bardem: directors and shared films'),
    'q4': ('q4_villeneuve_literary_adaptations.cypher', 'Denis Villeneuve: literary adaptations'),
    'q5': ('q5_dune_shared_novel.cypher', 'Films based on Dune and their principal credits'),
}
CORPUS = {
    'q4_corpus': ('q4_corpus_literary_works.cypher', '50-film corpus: director, film and literary work'),
    'q5_corpus': ('q5_corpus_shared_literary_works.cypher', '50-film corpus: shared literary works and credits'),
}


def corpus_ids():
    """Load and validate the 50 individual IMDb movie IDs."""
    manifest = ROOT / 'data/processed/corpus_manifest_50.csv'
    with manifest.open(encoding='utf-8-sig', newline='') as source:
        ids = [r.get('movie_id', '').strip() for r in csv.DictReader(source)]
    if len(ids) != 50 or len(set(ids)) != 50 or not all(re.fullmatch(r'tt\d+', mid) for mid in ids):
        raise ValueError(f'Expected 50 distinct IMDb movie IDs in {manifest}')
    return ids


def collect(tx, queries):
    """Execute each Cypher file and collect its columns and complete rows."""
    answers = {}
    for qid, filename, label, query, params in queries:

        cursor = tx.run(query, **params)
        fields = list(cursor.keys())
        rows = cursor.data()
        answers[qid] = {
            'title': label, 'query_file': f'queries/{filename}', 'columns': fields,
            'row_count': len(rows), 'status': 'ok' if rows else 'no_results', 'rows': rows,
        }
    return answers


def print_answers(answers):
    """Print a compact terminal summary of the query answers."""
    for qid, answer in answers.items():
        rows = answer['rows']
        print(f"\n{qid.upper()} | {answer['title']} | {len(rows)} rows")
        if not rows:
            print('  No matching records in the selected database.')
            continue
        if qid == 'q1':
            people = len({row['person_id'] for row in rows})
            print(f'  {len(rows)} credit records for {people} distinct people.')
        for i, row in enumerate(rows, 1):
            if qid == 'q1':
                line = f"{row['person_name']} ({row['person_id']}) - {row['role']}"
            elif qid == 'q2':
                first = ', '.join(row['first_movie_roles'])
                second = ', '.join(row['second_movie_roles'])
                line = f"{row['person_name']} - Part One: {first}; Part Two: {second}"
            elif qid == 'q3':
                line = f"{row['director_name']} - {row['movie_title']} ({row['year']})"
            elif qid in ('q4', 'q4_corpus'):
                line = f"{row['director_name']} - {row['movie_title']} ({row['year']}) - {row['work_title']}"
            else:
                line = f"{row['first_movie']} + {row['second_movie']} - {row['work_title']}"
            print(f'  {i:>2}. {line}')
            if qid in ('q5', 'q5_corpus'):
                for side in ('first', 'second'):
                    staff = ', '.join(f"{p['name']} ({p['role']})" for p in row[f'{side}_movie_staff'])
                    print(f"      {row[f'{side}_movie']}: {staff or 'No principal credits'}")


def export(out, report):
    """Write CSV and JSON files to a new UTC-stamped output directory."""
    out.mkdir(parents=True, exist_ok=False)
    for qid, answer in report['questions'].items():
        with (out / f'{qid}_results.csv').open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=answer['columns'])
            writer.writeheader()
            for row in answer['rows']:
                writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                                 for k, v in row.items()})
    (out / 'question_results.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )


def read_live_answers(args, queries, user, secret):
    """Execute the queries through a read-only session with telemetry disabled."""
    with GraphDatabase.driver(args.uri, auth=(user, secret), telemetry_disabled=True,
                              connection_timeout=5, max_transaction_retry_time=0) as driver:
        with driver.session(database=args.database) as session:
            return session.execute_read(collect, queries)


def run_with_credentials(args, queries):
    """Read the password from the environment, optional local settings, or a secure prompt."""
    if args.use_local_config and not os.getenv('NEO4J_PASSWORD'):
        from integrate_expansion50 import credentials
        try:
            user, secret = credentials()
        except (OSError, ValueError, KeyError, SyntaxError):
            print('No saved Neo4j credentials found. Enter the database password and press Enter.', flush=True)
        else:
            if user == args.user:
                print('Connecting with the saved local Neo4j credentials...', flush=True)
                try:
                    return read_live_answers(args, queries, user, secret)
                except AuthError:
                    print('The saved credentials did not work. Enter the database password and press Enter.', flush=True)
                    return read_live_answers(args, queries, user, password())
    if not os.getenv('NEO4J_PASSWORD'):
        print('Type your Neo4j password and press Enter. The characters will stay hidden.', flush=True)
    return read_live_answers(args, queries, args.user, password())


def main():
    cli = parser(__doc__)
    cli.add_argument('--question', type=str.lower, choices=['all', *FORMAL], default='all')
    cli.add_argument('--corpus', action='store_true', help='Also run the 50-film versions of the selected Q4/Q5.')
    cli.add_argument('--use-local-config', action='store_true', help='Try the existing local backend credentials first.')
    cli.add_argument('--output-dir', type=Path, help='New directory for this run; existing results are not overwritten.')
    args = cli.parse_args()
    if args.corpus and args.question not in ('all', 'q4', 'q5'):
        cli.error('--corpus is only available for all, Q4 or Q5')

    started = datetime.now(timezone.utc)
    out = args.output_dir or ROOT / 'outputs/live_questions' / started.strftime('%Y%m%dT%H%M%S%fZ')
    try:
        if out.exists():
            raise ValueError(f'Output directory already exists: {out}')
        selected = {qid: spec for qid, spec in FORMAL.items() if args.question in ('all', qid)}
        if args.corpus:
            selected.update({qid: spec for qid, spec in CORPUS.items() if args.question in ('all', qid[:2])})
        params = {'movie_ids': corpus_ids()} if args.corpus else {}
        queries = [(qid, filename, title, (ROOT / 'queries' / filename).read_text(encoding='utf-8-sig'),
                    params if qid in CORPUS else {})
                   for qid, (filename, title) in selected.items()]

        install(args.uri)
        answers = run_with_credentials(args, queries)
        export(out, {'source': 'live_neo4j', 'database': args.database, 'run_at_utc': started.isoformat(),
                     'corpus_size': len(params['movie_ids']) if args.corpus else None, 'questions': answers})
        print_answers(answers)
        print(f'\nLive results from Neo4j ({args.database}) saved to {out.resolve()}')
        return 0
    except AuthError:
        print('Neo4j authentication failed. Check the username and password.', file=sys.stderr)
    except (EOFError, KeyboardInterrupt):
        print('\nPassword entry cancelled. No results were exported.', file=sys.stderr)
    except (Neo4jError, DriverError) as exc:
        print(f'Live Neo4j query failed ({type(exc).__name__}): {exc}', file=sys.stderr)
    except (OSError, ValueError) as exc:
        print(f'Cannot complete the live query run: {exc}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
