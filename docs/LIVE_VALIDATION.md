# Live deployment checks

Checked December 25, 2026 at https://ali-irtza-medibot.streamlit.app/ after switching answer generation to Groq. The repository default model is `openai/gpt-oss-20b`.

These checks used the deployed chat and a real provider connection, rather than the mocked model used in automated tests.

| Question | Observed result | Citation article and PDF pages |
| --- | --- | --- |
| `what is diabeties?` | Generated an explanation; spelling correction retrieved the diabetes article | Diabetes mellitus: 1185, 1186 |
| `how to cure fever?` | Generated a general explanation that treatment depends on the underlying cause | Fever: 1491, 1492 |
| `What can cause it?` | Retained the fever topic and generated a contextual answer | Fever: 1491, 1490, 1492 |

The collapsed Sources controls were opened and their article titles and page-link destinations inspected. No API key or raw provider response is stored here.

The live checks revealed a citation formatting mismatch, fixed by rendering absent inline markers from validated structured IDs and normalizing grouped markers. Invalid or conflicting IDs are still rejected.

This is a small functional smoke check. It does not establish clinical accuracy, verify every generated claim, or guarantee future provider availability. The encyclopedia is the third edition from 2006 and may be outdated. Free-plan quotas are shared across visitors.
