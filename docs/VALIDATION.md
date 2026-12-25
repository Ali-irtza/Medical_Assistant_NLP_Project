# Validation

## Automated checks

Run `python -m pytest -q` after installing `requirements-dev.txt`. Tests cover the Streamlit conversation, retrieval, spelling correction, follow-ups, citation validation, response repair and provider errors. They use an original synthetic PDF and mocked Groq HTTP responses. No API credentials or Gale download are required.

GitHub Actions checks Python 3.11 and 3.12, including module compilation.

## Real-book retrieval

Run `python prepare_knowledge.py` to build the private Gale index, then `python evaluate_gale.py`. The script checks article selection for asthma, diabetes, the “diabeties” typo, fever and hypertension. All five checks passed in the recorded run: [gale-validation.json](gale-validation.json).

## Live deployment

Checked December 25, 2026 at https://ali-irtza-medibot.streamlit.app/ using a real Groq connection. The repository default model is `openai/gpt-oss-20b`.

| Question | Observed result | Citation article and PDF pages |
| --- | --- | --- |
| `what is diabeties?` | Generated an explanation and retrieved the diabetes article | Diabetes mellitus: 1185, 1186 |
| `how to cure fever?` | Generated a general explanation addressing the underlying cause | Fever: 1491, 1492 |
| `What can cause it?` | Retained the fever topic and generated a contextual answer | Fever: 1491, 1490, 1492 |

The Sources controls were opened and their article titles and page-link destinations inspected. No API keys, full source passages or raw provider responses are stored here.

## Limits of these checks

These are functional checks, not a clinical accuracy evaluation or a comprehensive retrieval benchmark. They do not verify every generated claim or guarantee future provider availability. The source is from 2006; free-plan quotas are shared across visitors.
