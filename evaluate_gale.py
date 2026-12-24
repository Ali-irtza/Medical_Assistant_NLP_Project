"""Non-content smoke report for an already prepared Gale index; no book download."""
import argparse
import json
from pathlib import Path
import time

from medibot_app.core import answer_question
from medibot_app.gale import SQLiteBookRetriever

QUESTIONS = ['What is asthma?', 'What is diabetes mellitus?', 'What is hypertension?',
             'What is anemia?', 'What is pneumonia?']


def evaluate(index_path):
    engine = SQLiteBookRetriever(index_path)
    checks = []
    for question in QUESTIONS:
        started = time.perf_counter()
        answer = answer_question(question, engine)
        checks.append({'question': question, 'status': answer.status,
                       'article_titles': [hit.passage.title for hit in answer.sources],
                       'pdf_pages': [hit.passage.page for hit in answer.sources],
                       'preview_words': sum(len(hit.passage.text.replace('…', '').split()) for hit in answer.sources),
                       'latency_ms': round((time.perf_counter() - started) * 1000, 2)})
    assert all(c['pdf_pages'] and c['preview_words'] <= 24 for c in checks)
    return {'scope': 'Ingestion and reference-search smoke checks; not medical accuracy or a relevance benchmark',
            'index': engine.metadata, 'checks': checks}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--index', type=Path, default=Path(__file__).parent / 'vectorstore/gale/book.sqlite')
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'docs/gale-validation.json')
    args = parser.parse_args()
    report = evaluate(args.index)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'index': report['index'], 'checks': len(report['checks'])}, indent=2))
