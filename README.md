# MediBot

**Ask a medical question. Get a clear answer grounded in the Gale encyclopedia, with citations you can inspect.**

[Live app](https://ali-irtza-medibot.streamlit.app/) · [Knowledge source](docs/SOURCES.md) · [Validation](docs/VALIDATION.md)

![Tests](https://github.com/Ali-irtza/Medical_Assistant_NLP_Project/actions/workflows/ci.yml/badge.svg)

MediBot is a retrieval-augmented medical information chatbot built with Python, Streamlit, SQLite FTS5 and Groq's GPT-OSS 20B. It searches *The Gale Encyclopedia of Medicine*, third edition (2006), then uses the retrieved passages to generate a concise explanation. A collapsed **Sources** section shows article titles and PDF page links.

## What it demonstrates

- Column-aware PDF extraction across 4,505 pages, producing 23,137 searchable passages.
- Article-aware retrieval, spelling correction such as “diabeties,” and follow-up topic handling.
- Structured model output with validated citation IDs, paraphrase checks and one repair attempt.
- Clear handling of missing credentials, unsupported questions, provider failures and quota limits.
- Automated tests and a live Streamlit deployment.

## Run locally

Use Python 3.11 or 3.12.

```bash
git clone https://github.com/Ali-irtza/Medical_Assistant_NLP_Project.git
cd Medical_Assistant_NLP_Project
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` and add your key from [Groq Console](https://console.groq.com/keys):

```toml
GROQ_API_KEY = "your-groq-api-key"
```

Then start the app:

```bash
streamlit run app.py
```

The first run downloads the configured PDF and builds a private search index. Later requests reuse the cache. To prepare it separately, run `python prepare_knowledge.py`.

Environment variables or a root `.env` file are also supported; see `.env.example`. The default model is `openai/gpt-oss-20b`. Optional `GROQ_MODEL` overrides must support strict JSON schema, low reasoning effort and the configured reasoning-output settings. Never commit real keys.

Groq's Free plan has shared request and token limits. Check your account's [current limits](https://console.groq.com/settings/limits). A repair attempt can use a second request; the app reports quota errors without switching providers.

## Architecture

`app.py` manages the conversation. `medibot_app/gale.py` verifies the PDF checksum, builds the disk-based index and retrieves relevant article passages. `medibot_app/providers.py` sends the question, recent conversation and evidence to Groq. `medibot_app/core.py` checks the response and constructs citations before the answer is displayed.

The PDF and extracted text stay in ignored runtime directories (`data/private/` and `vectorstore/`). They are not included in GitHub. Source metadata lives in `data/gale_source.json`.

## Test

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
# Optional: requires the prepared Gale index
python evaluate_gale.py
```

Tests use original PDF fixtures and mocked provider responses, with no API key or book download required. GitHub Actions runs them on Python 3.11 and 3.12. [Validation notes](docs/VALIDATION.md) cover real-book retrieval checks and successful live Groq conversations.

## Deploy

In Streamlit Community Cloud, select this repository, branch `main`, entrypoint `app.py`, and Python 3.12. Add `GROQ_API_KEY` under deployment **Secrets**. The host needs access to the configured PDF URL during first preparation.

## Scope and privacy

This is an educational portfolio project. The source dates from 2006 and may be outdated. MediBot cannot diagnose, prescribe or assess emergencies. Citation checks do not prove clinical accuracy or that every claim is supported.

Questions and retrieved passages are sent to Groq. Avoid entering private health information. Conversation history is limited to the current session; hosting services may retain technical logs.

Built by [Ali Irtza](https://github.com/Ali-irtza).
