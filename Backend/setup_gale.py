"""Download the owner-supplied source and build its ignored local search index."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from medibot_app.gale import ensure_gale_collection

if __name__ == "__main__":
    retriever = ensure_gale_collection()
    print(json.dumps(retriever.metadata, indent=2))
