"""Prepare the ignored local Gale PDF and search index."""
import json

from medibot_app.gale import ensure_gale_collection

if __name__ == "__main__":
    retriever = ensure_gale_collection()
    print(json.dumps(retriever.metadata, indent=2))
