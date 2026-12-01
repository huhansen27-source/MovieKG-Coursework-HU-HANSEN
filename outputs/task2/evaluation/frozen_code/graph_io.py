"""Shared connection and graph statistics helpers for Task 1."""
import argparse
import getpass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parser(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument('--uri', default=os.getenv('NEO4J_URI', 'bolt://127.0.0.1:7687'))
    p.add_argument('--user', default=os.getenv('NEO4J_USER', 'neo4j'))
    p.add_argument('--database', default=os.getenv('NEO4J_DATABASE', 'neo4j'))
    return p


def password():
    return os.getenv('NEO4J_PASSWORD') or getpass.getpass('Neo4j password: ')


def statistics(session):
    queries = {
        'Movie': 'MATCH (m:Movie) RETURN count(m) AS n',
        'Person': 'MATCH (p:Person) RETURN count(p) AS n',
        'PARTICIPATED_IN': 'MATCH (:Person)-[r:PARTICIPATED_IN]->(:Movie) RETURN count(r) AS n',
    }
    return {name: session.run(q).single()['n'] for name, q in queries.items()}
