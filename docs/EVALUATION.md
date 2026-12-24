# Evaluation scope

Run `python evaluate.py` to reproduce `docs/evaluation.json`. Run `python evaluate.py --check` to compare the checked-in result with the current code and corpus.

The evaluation uses 12 manually authored in-scope questions and 6 negative/routing examples. Retrieval reports top-1 hit rate and recall@3 against the expected passage IDs. Negative examples check no-evidence and limited rule-based routing. Exact questions and per-case results are included in the JSON file.

This is a small development set written for a seven-passage starter corpus. It is not a held-out benchmark, medical accuracy score, clinical validation or measurement of Mistral output. It tests only the default BM25 retrieval and rule-based paths. The optional MiniLM/FAISS index and hosted generation require separate evaluation with authorized data and the configured model.

A source being retrieved or cited does not establish that a generated answer faithfully reflects it. Rule-based scope checks can miss paraphrases and context, including urgent situations. The application is an educational evidence explorer, not a triage system.
