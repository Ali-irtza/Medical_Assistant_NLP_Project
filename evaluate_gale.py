"""Check real Gale retrieval separately from model answer quality."""
import argparse
import json
from pathlib import Path
import time

from medibot_app.gale import SQLiteBookRetriever

CASES = [
    ('What is asthma?', 'Asthma'),
    ('what is diabeties?', 'Diabetes mellitus'),
    ('What is diabetes?', 'Diabetes mellitus'),
    ('how to cure fever?', 'Fever'),
    ('What is hypertension?', 'Hypertension')
]


def evaluate(index_path):
    engine = SQLiteBookRetriever(index_path)
    checks = []
    for question, title in CASES:
        started = time.perf_counter()
        hits = engine.search(question)
        checks.append({'question': question, 'expected_article': title,
                       'first_article': hits[0].passage.title if hits else None,
                       'pdf_pages': [h.passage.page for h in hits],
                       'latency_ms': round((time.perf_counter() - started) * 1000, 2)})
    assert all(c['first_article'] == c['expected_article'] for c in checks)
    return {'scope': 'Small retrieval regression set using the real Gale index; no model answers or clinical accuracy measured',
            'index': engine.metadata, 'checks': checks}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--index', type=Path, default=Path(__file__).parent / 'vectorstore/gale/book.sqlite')
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'docs/gale-validation.json')
    args = parser.parse_args()
    report = evaluate(args.index)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'checked': len(report['checks']), 'passed': len(report['checks'])}, indent=2))
