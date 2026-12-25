# MediBot

**Ask a medical question → retrieve Gale evidence → generate a supported answer → optionally inspect citations.**

[Open the deployed app](https://ali-irtza-medibot.streamlit.app/) · [Source provenance](docs/SOURCES.md)

![Tests](https://github.com/Ali-irtza/Medical_Assistant_NLP_Project/actions/workflows/ci.yml/badge.svg)

MediBot is a focused medical information chatbot using *The Gale Encyclopedia of Medicine*, third edition (2006). Every supported question retrieves relevant passages and sends them to a Groq-hosted GPT-OSS 20B model to produce a concise, cited explanation. Sources are available below the answer in a collapsed section.

## Run it

Requires Python 3.11 or 3.12 and a Groq API key.

```bash
git clone https://github.com/Ali-irtza/Medical_Assistant_NLP_Project.git
cd Medical_Assistant_NLP_Project
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` and set:

```toml
GROQ_API_KEY = "your-groq-api-key"
GROQ_MODEL = ""
```

An empty `GROQ_MODEL` uses `openai/gpt-oss-20b`. The adapter requests strict JSON output and low reasoning effort, and excludes reasoning from the response. Optional overrides must support those settings. Create a key at [Groq Console](https://console.groq.com/keys). Never commit real credentials. Environment variables and a local root `.env` are also supported.

Groq offers a rate-limited Free plan for the default model. Check your account's [current limits](https://console.groq.com/settings/limits); quota is shared across app visitors, and one invalid-answer repair may use a second request. The app reports rate limits without silently switching providers or models. Old `HF_TOKEN` and `HF_MODEL` settings are no longer used.

```bash
# Optional: prepare the private book cache before starting the interface.
python prepare_knowledge.py
streamlit run app.py
```

The first preparation downloads the exact owner-supplied PDF and builds its private index. Later requests use the cache. If no token is configured, chat clearly reports that model setup is incomplete. Provider errors produce a generation error, never a source list presented as an answer.

## How it works

```mermaid
flowchart LR
    Q[Question] --> R[Gale retrieval]
    R --> G[Groq answer generation]
    G --> V[Citation validation]
    V --> A[Plain-language answer]
    A --> S[Optional Sources section]
```

The 4,505-page PDF yields 4,489 pages with readable text and 23,137 indexed passages. SQLite FTS5 keeps the index on disk. Column-aware extraction preserves article headings and one-based PDF page locations. Title matching prioritizes the relevant encyclopedia entry, while question intent helps find sections about causes, symptoms or treatment. Medical spelling corrections use the book's own title vocabulary, including the reported “diabeties” example.

Short follow-ups retain the previous article topic. The model receives the current question, recent conversation and retrieved evidence, with instructions to use only the evidence for factual claims. Generated answers require valid citation IDs. The app adds inline markers from those IDs when the model returns plain answer text, normalizes grouped markers, and rejects conflicting references. One repair attempt is allowed for malformed responses. Unsupported questions remain unanswered rather than receiving invented medical information.

The Sources section provides article titles and page links. Full passages are kept in the private retrieval context. The PDF and extracted text remain in ignored runtime storage, outside GitHub.

## Validation

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
# Requires an already prepared local Gale index:
python evaluate_gale.py
```

Tests exercise the complete question → retrieval → generation → answer → citations flow using original PDF fixtures and a mocked model. They also cover missing credentials, provider failures, bad citations, spelling correction, treatment-intent retrieval, follow-ups, page locations and the simplified Streamlit UI.

[`docs/gale-validation.json`](docs/gale-validation.json) separately records regression checks against the real book for asthma, diabetes, the “diabeties” typo, fever and hypertension. This is a small retrieval check, not a relevance benchmark or proof of medical accuracy. Mocked model tests do not establish live provider availability or factual answer quality.

The [live deployment checks](docs/LIVE_VALIDATION.md) record three successful Groq-backed chat checks on December 25, 2026, including typo handling, fever questions and a contextual follow-up. These are functional checks, not a clinical accuracy evaluation.

## Deploy

Streamlit Community Cloud: use this repository, branch `main`, entrypoint `app.py`, and Python 3.12. Add `GROQ_API_KEY` in the app's deployment Secrets; optionally set `GROQ_MODEL`. No extra enable flag is needed. The host needs access to the configured PDF URL on first preparation.

```bash
docker build -t medibot .
docker run --rm -p 8501:8501 -e GROQ_API_KEY="$GROQ_API_KEY" medibot
```

The container runs as a non-root user. Its private PDF and index directories can be persisted between deployments. The Docker recipe is included; it has not been built in this workspace.

## Code map

| File | Purpose |
| --- | --- |
| `app.py` | Single chat interface and optional citations |
| `medibot_app/core.py` | Answer pipeline and validation |
| `medibot_app/gale.py` | Verified PDF download, indexing and retrieval |
| `medibot_app/providers.py` | Groq model integration |
| `prepare_knowledge.py` | Prepare the book cache |
| `tests/` | Workflow, retrieval and provider tests |
| `MediBot Report.pdf` | Original prototype report, retained for project history |

The source is from 2006 and may be outdated. MediBot provides general educational information; it cannot diagnose, prescribe or assess emergencies. Citation validation does not prove that every claim is supported. Questions and retrieved passages are transmitted to Groq; avoid entering private health information. The app retains a limited history in the current session and writes no chat database, while hosting services may retain technical logs.

Built by [Ali Irtza](https://github.com/Ali-irtza).
