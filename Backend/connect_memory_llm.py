"""CLI retrieval example; no work or model downloads occur on import."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from medibot_app.core import BM25Retriever, answer_question, load_passages


def main():
    parser = argparse.ArgumentParser(description="Search the MediBot starter collection")
    parser.add_argument("question", nargs="?", default="How long should I wash my hands?")
    args = parser.parse_args()
    result = answer_question(args.question, BM25Retriever(load_passages()))
    print(result.text)
    for i, hit in enumerate(result.sources, 1):
        print(f"[{i}] {hit.passage.source}: {hit.passage.url or hit.passage.page}")


if __name__ == "__main__":
    main()
