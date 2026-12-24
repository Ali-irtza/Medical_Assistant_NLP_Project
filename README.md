# MediBot — Medical Reference Explorer

**Search The Gale Encyclopedia of Medicine and trace results to their PDF pages.**

![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://github.com/Ali-irtza/Medical_Assistant_NLP_Project/actions/workflows/ci.yml/badge.svg)

MediBot began as a medical PDF chatbot using MiniLM, FAISS and Mistral. The default collection now uses the actual **4,505-page, third-edition Gale PDF supplied by the repository owner**. A disk-based SQLite FTS5 index makes this large reference searchable on a small hosted instance. Article headings and page numbers are preserved; optional Hugging Face generation can synthesize the retrieved evidence.

## Live demo

**[Open MediBot](https://ali-irtza-medibot.streamlit.app/)**. Select **Gale encyclopedia**, ask a general reference question such as “What is asthma?”, and expand **Inspect retrieved evidence**. Results include brief previews and links to the corresponding PDF pages. The initial download and index build take longer than an ordinary search; subsequent requests use the cached index. Free hosting may also sleep between visits.

![Deployed MediBot using the Gale encyclopedia and linking to PDF page 454](docs/gale-live.jpg)

The deployed Gale collection, article search and PDF page links were verified on December 25, 2026.

The default Gale mode is **reference search**. It does not present an uncited or fabricated medical explanation when no generation provider is configured. The source is a **2006 edition**, so it should be treated as a historical educational reference and checked against current guidance.

The **Public health starter** remains available as a small offline demo with seven attributed CDC summaries. The earlier [starter conversation export](docs/sample-conversation.json) demonstrates that separate collection.

## Run locally

```bash
git clone https://github.com/Ali-irtza/Medical_Assistant_NLP_Project.git
cd Medical_Assistant_NLP_Project
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python Backend/setup_gale.py
streamlit run app.py
```

Requires Python 3.11 or 3.12. `setup_gale.py` downloads the exact owner-supplied PDF, checks its byte count and SHA-256, and builds the local index. The app can also prepare the collection on its first visit. The PDF is about 61.4 MiB. If its remote bytes change, preparation stops instead of silently indexing a different document.

To run the small starter without downloading the book, set `MEDIBOT_ENABLE_GALE=false` in the environment or Streamlit secrets. A local root `.env` is supported.

## Source and storage

The original report names *The Gale Encyclopedia of Medicine*. The owner supplied a third-edition PDF URL, recorded in [`data/gale_source.json`](data/gale_source.json) with its edition, year, size and checksum.

| Path | Contents | Committed to Git? |
| --- | --- | --- |
| `data/gale_source.json` | Provenance and expected file fingerprint | Yes |
| `data/private/gale-encyclopedia-of-medicine-3rd-edition.pdf` | Downloaded book | No |
| `vectorstore/gale/book.sqlite` | Search index and extracted text | No |
| `docs/gale-validation.json` | Non-content validation results and citation page numbers | Yes |

The application processes the PDF in its own runtime; the book and its extracted text are not bundled in the public repository or container image. Public results and conversation exports contain brief previews totaling at most 24 words per Gale answer, plus source metadata and page links. The full passages are available internally to the optional generation step. This storage design does not establish redistribution or other licensing rights; provenance is documented without claiming that the linked copy is openly licensed.

## Retrieval and answer flow

```mermaid
flowchart TD
    P[Owner-supplied Gale PDF] --> C[Verify checksum and extract text]
    C --> I[Column-aware sections + article headings + PDF pages]
    I --> DB[Private SQLite FTS5 index]
    Q[Question] --> S[Input and scope checks]
    S --> DB
    DB --> R[Ranked references with page citations]
    R --> UI[Brief previews and source links]
    R -->|Provider configured and consent given| G[Hugging Face synthesis]
    G --> V[Citation and response checks]
    V -->|Valid| A[Cited paraphrased explanation]
    V -->|Unavailable or invalid| UI
```

The book index keeps the two-column reading order and identifies article headings from the PDF's heading styles. Page-local sections are split into 1,000-character chunks with 150-character overlap. FTS5 uses English stemming and weighted article titles. Definition queries prioritize an exact matching article title; other queries use ranked full-text search. Duplicate citation pages are removed.

Search ranking is a relevance signal, not medical confidence. A matching article or a valid citation does not prove an answer's factual accuracy. Page citations are **one-based PDF reader pages**, which can differ from the printed page numbers in individual volumes.

## Optional generated explanations

Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml`, or supply environment variables:

```toml
HF_TOKEN = "your-token"
HF_MODEL = "mistralai/Mistral-7B-Instruct-v0.2"
ALLOW_GENERATION = true
MEDIBOT_ENABLE_GALE = true
```

A configured token and model expose the generation toggle and permission checkbox. Generation sends the current question and retrieved passages to the configured Hugging Face inference provider. Earlier conversation turns are not included. Select a model available to your account/provider; the original Mistral identifier is retained as an example, without guaranteeing hosted availability. Quotas, charges and data handling depend on that service. Never commit tokens.

Generated responses must have valid local citation IDs, stay concise, and paraphrase rather than repeat long book passages. Invalid output or service failures fall back to references. These checks validate structure and some copying patterns, not factual entailment. Live generation has not been validated with this Gale collection.

## Other authorized PDF collections: MiniLM and FAISS

The original semantic pipeline remains available separately:

```bash
python -m pip install -r requirements-live.txt
# Place text-based PDFs you have permission to process in data/private.
python Backend/create_memory.py --data-dir data/private --output vectorstore/db_faiss
streamlit run app.py
```

Select **Local PDF collection**. The semantic pipeline uses `sentence-transformers/all-MiniLM-L6-v2`, normalized embeddings and FAISS cosine search. Its generic chunking uses 700 characters with 100-character overlap. JSON metadata and a file manifest replace pickle-based document loading. Build and load only indexes you trust. Scanned PDFs require OCR first; rebuild old LangChain/pickle indexes from the original documents. Restart the app after rebuilding a loaded collection.

## Validation

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python evaluate.py --check
python evaluate_gale.py --index vectorstore/gale/book.sqlite
```

Tests use original synthetic PDF fixtures and mocked provider responses. They cover book ingestion, page locations, file checksums, SQL/FTS query handling, bounded public previews and exports, generation fallback, Streamlit collection switching, and a FAISS file round-trip with deterministic vectors. CI downloads no encyclopedia and no embedding model. It runs on Python 3.11 and 3.12.

[`docs/gale-validation.json`](docs/gale-validation.json) records the real book's index counts, sample search page references and timings, without publishing extracted passages. These are ingestion and retrieval smoke checks, not a held-out relevance benchmark or clinical evaluation.

The separate starter collection has a [12-question development report](docs/evaluation.json) and [documented methodology](docs/EVALUATION.md). Its results do not measure Gale retrieval or LLM accuracy.

## Deployment

Streamlit Community Cloud: repository `Ali-irtza/Medical_Assistant_NLP_Project`, branch `main`, entrypoint `app.py`. The default requirements support Gale search and optional hosted generation. Startup requires access to the PDF host. If it is unavailable, the app reports that failure and lets the user explicitly choose the starter collection.

```bash
docker build -t medibot .
docker run --rm -p 8501:8501 medibot
```

The container runs as a non-root user with writable private-data and index directories. It downloads and indexes the book at runtime. For repeat deployments, persist those directories in private volumes. The Docker recipe is included but has not been built in this workspace.

## Repository guide

| Path | Purpose |
| --- | --- |
| `app.py` | Chat, collection selection, citations, export |
| `medibot_app/gale.py` | Verified download and disk-based book retrieval |
| `medibot_app/core.py` | Starter retrieval, scope routing, response validation |
| `medibot_app/indexing.py` | Optional MiniLM/FAISS PDF pipeline |
| `medibot_app/providers.py` | Hugging Face generation |
| `Backend/setup_gale.py` | Prepare the Gale collection |
| `evaluate_gale.py`, `tests/` | Reproducible checks |
| `docs/SOURCES.md` | Source provenance |
| `MediBot Report.pdf` | Historical prototype report |

## Intended use

MediBot is an educational portfolio project. It cannot diagnose, prescribe, determine doses or assess emergencies. Conservative routing rules can miss wording and context; this is not a triage system. The encyclopedia is dated, PDF extraction can misread layouts, and retrieval can miss relevant evidence. Personal health concerns require qualified care.

A limited conversation history stays in the current Streamlit session, with no chat database written by the app. Hosting providers may retain technical logs. Avoid entering patient identifiers or private health details in a public demo.

Built by [Ali Irtza](https://github.com/Ali-irtza).
