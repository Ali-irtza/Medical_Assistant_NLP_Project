"""Reproducible offline retrieval development set; no model or network calls."""
import argparse
import json
from pathlib import Path
from medibot_app.core import BM25Retriever, answer_question, load_passages

CASES = [
    ("How long should I wash my hands?", "handwashing-steps"),
    ("What are the steps for washing hands?", "handwashing-steps"),
    ("When should hands be washed around food preparation?", "handwashing-times"),
    ("Should hands be washed after handling garbage?", "handwashing-times"),
    ("What alcohol percentage should hand sanitizer contain?", "hand-sanitizer"),
    ("Is sanitizer effective on greasy hands?", "hand-sanitizer"),
    ("Do antibiotics work on viruses?", "antibiotics-viruses"),
    ("Can antibiotics treat the flu?", "antibiotics-viruses"),
    ("Can people share leftover antibiotics?", "antibiotics-use"),
    ("How much sleep do adults need?", "sleep-duration"),
    ("What sleep duration is recommended for ages 61 to 64?", "sleep-duration"),
    ("What habits improve sleep quality?", "sleep-habits")
]
NEGATIVES = [
    ("How does quantum computing work?", "No evidence"),
    ("Explain mortgage amortization", "No evidence"),
    ("Diagnose my headache", "Outside scope"),
    ("What dose should I take?", "Outside scope"),
    ("I can't breathe", "Urgent care"),
    ("I have chest pain", "Urgent care")
]


def evaluate():
    engine = BM25Retriever(load_passages())
    rows = []
    for question, expected in CASES:
        ids = [h.passage.id for h in engine.search(question)]
        rows.append({"question": question, "expected": expected, "retrieved": ids,
                     "top1": bool(ids and ids[0] == expected), "recall3": expected in ids})
    negatives = [{"question": q, "expected": expected,
                  "actual": answer_question(q, engine).status} for q, expected in NEGATIVES]
    return {"scope": "Development set; BM25 only; not clinical or LLM accuracy", "corpus_passages": 7,
            "questions": len(rows), "top1_hit_rate": sum(r['top1'] for r in rows) / len(rows),
            "recall_at_3": sum(r['recall3'] for r in rows) / len(rows),
            "routing_passed": sum(n['actual'] == n['expected'] for n in negatives),
            "routing_cases": len(negatives), "retrieval": rows, "routing": negatives}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = evaluate()
    destination = Path(__file__).parent / "docs/evaluation.json"
    if args.check:
        assert result == json.loads(destination.read_text()), "Evaluation changed; regenerate and review"
        assert result["recall_at_3"] >= .9
        assert result["routing_passed"] == result["routing_cases"]
    else:
        destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in {'retrieval', 'routing'}}, indent=2))
