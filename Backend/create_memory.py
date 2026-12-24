"""Build a private PDF index. python Backend/create_memory.py --help"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from medibot_app.indexing import build_index, pdf_passages


def main():
    parser = argparse.ArgumentParser(description="Index authorized text PDFs with MiniLM and FAISS")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/private")
    parser.add_argument("--output", type=Path, default=ROOT / "vectorstore/db_faiss")
    args = parser.parse_args()
    documents = pdf_passages(args.data_dir)
    build_index(documents, args.output)
    print(f"Indexed {len(documents)} passages into {args.output}")


if __name__ == "__main__":
    main()
