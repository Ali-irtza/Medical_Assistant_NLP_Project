# MediBot — Health Evidence Explorer

**Ask a health information question, inspect the retrieved evidence, and trace it to its source.**

![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://github.com/Ali-irtza/Medical_Assistant_NLP_Project/actions/workflows/ci.yml/badge.svg)

MediBot began as a medical PDF chatbot using MiniLM embeddings, FAISS and Mistral. This version makes the evidence workflow reproducible: a small public-health collection runs immediately, while authorized PDF collections can use the semantic RAG pipeline. Answers expose their evidence and preserve source locations instead of treating fluent text as proof of accuracy.

## Live demo

**[Open MediBot](https://ali-irtza-medibot.streamlit.app/)** — ask a question, expand the evidence, and follow the source link. The public starter runs without API keys. If the free hosted app is asleep, wake it and wait for startup.

The deployed question, evidence and no-evidence flows were verified on December 24, 2026. This deployment uses source excerpts from the starter collection. Hosted LLM output and the original encyclopedia collection have not been validated.

![Deployed MediBot answering a question with inspectable source evidence](docs/live-demo.jpg)

[View the sample conversation exported by the deployed app](docs/sample-conversation.json).

## Try the starter demo

```bash
git clone https://github.com/Ali-irtza/Medical_Assistant_NLP_Project.git
cd Medical_Assistant_NLP_Project
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Requires Python 3.11 or 3.12. The starter collection needs no token, model download or external inference service. Try “How long should I wash my hands?”, open **Inspect retrieved evidence**, and follow the source link. Ask about an unrelated topic to see the no-evidence response. Conversation history can be cleared or exported as JSON.

The starter collection contains seven manually written summaries attributed to three CDC pages, covering hand hygiene, antibiotic use and sleep. Web evidence uses section names and source URLs; PDF evidence uses actual one-based page numbers. [Read the source provenance](docs/SOURCES.md).

## What the project demonstrates

- **Reproducible retrieval:** a lightweight BM25 baseline with title weighting and common word normalization, an absolute score floor and a relative cutoff for weak secondary matches, plus an optional MiniLM/FAISS semantic retriever for PDFs.
- **Inspectable evidence:** retrieved passages, source locations and ranking scores remain attached to each answer in the conversation.
- **Grounded answer paths:** the default displays the highest-ranked source excerpt. Optional Hugging Face generation receives the retrieved evidence and must return valid citation IDs; failed or malformed responses fall back to the excerpt.
- **Explicit limits:** unanswered questions stay unanswered. Simple rules route some urgent or personal treatment requests away from retrieval; these rules are not comprehensive medical triage.
- **Separate concerns:** retrieval, ingestion, provider access and Streamlit presentation have independent modules and tests.
- **Safer index storage:** FAISS files and JSON metadata replace pickle-based document loading. A manifest checks file consistency and embedding dimensions. Load only indexes you build and trust.

```mermaid
flowchart TD
    Q[Question] --> S[Input and scope checks]
    S --> R[BM25 starter or MiniLM + FAISS PDF search]
    R --> T{Relevant passage found?}
    T -->|No| N[No-evidence response]
    T -->|Yes| E[Source excerpt]
    T -->|Generation enabled| G[Hugging Face model + evidence]
    G --> V[Citation ID validation]
    V -->|Invalid or service error| E
    V -->|Valid| A[Cited generated answer]
    E --> UI[Chat with inspectable evidence]
    A --> UI
```

## Use an authorized PDF collection

```bash
python -m pip install -r requirements-live.txt
mkdir -p data/private
# Add text-based PDFs you have permission to process to data/private.
python Backend/create_memory.py --data-dir data/private --output vectorstore/db_faiss
streamlit run app.py
```

Select **Local PDF collection**. Restart the app after rebuilding an index that was already loaded. Paths are resolved from the repository location; ingestion also accepts explicit paths. The indexer extracts each PDF page, splits text into 700-character chunks with 100-character overlap, embeds with `sentence-transformers/all-MiniLM-L6-v2`, and stores normalized vectors for cosine similarity. Scanned PDFs need OCR before indexing. Private PDFs and generated indexes are excluded from Git.

The index contains `index.faiss`, `passages.json` and `manifest.json`. It must be rebuilt from the authorized PDFs when migrating from the old LangChain/pickle format. File hashes detect inconsistent files; they are not a substitute for trusting the index's origin. The semantic relevance threshold is a configurable heuristic in `SemanticRetriever`, not a calibrated medical confidence score.

## Optional generated answers

Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml`, or use the environment variables in `.env.example` (a root `.env` is loaded locally):

```toml
HF_TOKEN = "your-token"
HF_MODEL = "mistralai/Mistral-7B-Instruct-v0.2"
ALLOW_GENERATION = true
```

With a configured model and token, the app shows a generation toggle and permission checkbox. Generation sends the current question and retrieved passages to the configured Hugging Face inference provider; it does not send earlier conversation turns. Choose a model available to your account/provider. The original Mistral model identifier is retained as an example, and hosted availability is not guaranteed. Provider quotas, charges and data handling depend on that service. Never commit credentials.

The application validates citation structure and IDs, not factual entailment. A valid citation can still accompany an unsupported claim. Hosted generation has not been evaluated in the checked-in development report.

## Evaluation and tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python evaluate.py --check
```

The [reproducible development report](docs/evaluation.json) includes every question and result: **12/12 expected passages ranked first**, **12/12 appeared in the top three**, and **6/6 negative/routing examples passed**. These questions were manually written for this seven-passage corpus and used during development, including retrieval tuning. They are not a held-out benchmark or evidence of medical accuracy. See [evaluation scope](docs/EVALUATION.md).

Tests cover retrieval and no-evidence behavior, invalid citations, provider failure fallback, input limits, scope routing, text chunking, one-based PDF metadata, a real FAISS file round-trip with deterministic test vectors, manifest consistency, CLI usage from another directory, and the token-free Streamlit chat/evidence/clear workflow. The FAISS round-trip does not download or evaluate MiniLM. GitHub Actions runs on Python 3.11 and 3.12.

## Deployment

Streamlit Community Cloud: select this repository, branch `main`, and entrypoint `app.py`. The default `requirements.txt` supports the public starter and optional hosted generation. To deploy a private semantic collection, install `requirements-live.txt` in that environment and provision an authorized index separately.

```bash
docker build -t medibot .
docker run --rm -p 8501:8501 medibot
```

The Docker configuration runs the starter app as a non-root user. For generation, supply runtime credentials securely. The Docker recipe is included; a container build is not part of the CI workflow.

## Repository guide

| Path | Purpose |
| --- | --- |
| `app.py` | Streamlit app |
| `medibot_app/core.py` | Retrieval, answer routing, citations |
| `medibot_app/indexing.py` | PDF ingestion and semantic search |
| `medibot_app/providers.py` | Optional Hugging Face generation |
| `data/demo_sources.json` | Attributed public-health summaries |
| `Backend/` | CLI index builder, CLI question example, legacy app entrypoint |
| `evaluate.py`, `tests/` | Reproducible checks |
| `docs/` | Sources, evaluation methodology and results |
| `MediBot Report.pdf` | Original prototype report; retained for project history |

## Intended use and limitations

This is an educational portfolio project for exploring evidence retrieval. It cannot diagnose, prescribe, determine doses or assess emergencies. The tiny starter collection cannot answer general medical questions comprehensively. Lexical search can miss paraphrases; semantic search can retrieve related but insufficient evidence. Rule-based routing can miss urgent wording. Verify the underlying source and seek qualified care for personal health concerns.

The app keeps a limited conversation history in the current Streamlit session and writes no chat database. Hosting providers may retain technical logs; do not enter patient identifiers or other private health information into a public demo. CDC is not affiliated with this project.

Built by [Ali Irtza](https://github.com/Ali-irtza).
