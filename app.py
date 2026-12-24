"""Streamlit entrypoint: streamlit run app.py."""
import json
import os
from pathlib import Path
import time

import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

from medibot_app.core import BM25Retriever, answer_question, load_passages

st.set_page_config(page_title="MediBot · Health Evidence", page_icon="✚", layout="wide")
st.markdown("""<style>
.block-container{max-width:1180px;padding-top:2.4rem}
[data-testid="stSidebar"]{border-right:1px solid #d9e5ea}
h1{letter-spacing:-.055rem} [data-testid="stChatMessage"]{border:1px solid #e0e9ed;border-radius:14px}
</style>""", unsafe_allow_html=True)


def setting(key, default=""):
    value = os.getenv(key)
    if value is None:
        try:
            value = st.secrets.get(key, default)
        except Exception:
            value = default
    return str(value).strip()


@st.cache_resource
def demo_retriever():
    return BM25Retriever(load_passages())


@st.cache_resource
def pdf_retriever(directory):
    from medibot_app.indexing import SemanticRetriever
    return SemanticRetriever(Path(directory))


@st.cache_resource
def gale_retriever(source_fingerprint):
    from medibot_app.gale import ensure_gale_collection
    return ensure_gale_collection()


book_enabled = setting("MEDIBOT_ENABLE_GALE", "true").lower() in {"true", "1", "yes"}
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.markdown("### MediBot")
    st.caption("Health evidence explorer")
    choices = (["Gale encyclopedia"] if book_enabled else []) + ["Public health starter", "Local PDF collection"]
    collection = st.radio("Knowledge collection", choices)
    st.divider()
    if collection == "Gale encyclopedia":
        st.markdown("**Gale collection**")
        st.caption("The Gale Encyclopedia of Medicine · 3rd edition · 2006 · 4,505 PDF pages")
    else:
        st.markdown("**Starter collection**")
        st.caption("7 short, attributed summaries covering hand hygiene, antibiotics and sleep. Sources checked December 24, 2026.")
    st.markdown("**How answers work**")
    st.caption("Search results include brief previews and PDF page links. A configured inference provider can generate a cited explanation." if collection == "Gale encyclopedia" else "Questions retrieve source passages. The default answer shows the best matching excerpt, with evidence you can inspect.")
    st.markdown("[GitHub repository](https://github.com/Ali-irtza/Medical_Assistant_NLP_Project)")
    if st.button("Clear conversation", key="clear", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    st.caption("Avoid entering personal health details. Conversation history is held in the current Streamlit session. Hosting services may retain technical logs.")

st.title("MediBot")
st.write("Search the Gale encyclopedia and follow references to its source pages." if collection == "Gale encyclopedia" else "Explore health information. See the evidence behind each answer.")
if collection == "Gale encyclopedia":
    st.caption("Source published in 2006 · Historical reference; verify current medical guidance")
st.caption("Educational portfolio project · Cannot diagnose, prescribe or assess urgent symptoms")

retriever = None
if collection == "Gale encyclopedia":
    try:
        config_text = (Path(__file__).parent / "data/gale_source.json").read_text()
        with st.spinner("Preparing the Gale collection. The first visit downloads and indexes the PDF; later searches use the cached index."):
            retriever = gale_retriever(config_text)
        metadata = retriever.metadata
        st.caption(f"{metadata['text_pages']:,} pages with text · {metadata['chunks']:,} indexed passages · SQLite full-text search")
    except Exception:
        st.error("The Gale collection could not be prepared. Check the source connection and local cache, or select the public health starter collection.")
elif collection == "Public health starter":
    retriever = demo_retriever()
else:
    directory = setting("MEDIBOT_INDEX_PATH", str(Path(__file__).parent / "vectorstore/db_faiss"))
    if not (Path(directory) / "manifest.json").exists():
        st.info("No local PDF index is available. Build one with `python Backend/create_memory.py --data-dir data/private --output vectorstore/db_faiss`, then select this collection again.")
    else:
        try:
            retriever = pdf_retriever(directory)
        except Exception:
            st.error("The PDF collection could not be loaded. Check optional dependencies and rebuild the index if its files changed.")

token, model = setting("HF_TOKEN"), setting("HF_MODEL")
generation_enabled = setting("ALLOW_GENERATION", "false").lower() == "true" and bool(token and model)
generator = None
if generation_enabled:
    synthesize = st.toggle("Generate a short answer from the evidence", value=False)
    if synthesize:
        st.caption("Generation sends this question and retrieved passages to the configured Hugging Face inference provider.")
        if st.checkbox("I agree to send this question and evidence to the configured provider."):
            from medibot_app.providers import make_generator
            generator = make_generator(token, model)

if "active_collection" not in st.session_state or st.session_state.active_collection != collection:
    st.session_state.messages = []
    st.session_state.active_collection = collection


def show_answer(answer):
    st.markdown(answer["text"])
    st.caption(answer["method"] + " · " + answer["status"])
    if answer["notice"]:
        st.info(answer["notice"])
    if answer["sources"]:
        with st.expander("Inspect retrieved evidence"):
            for i, hit in enumerate(answer["sources"], 1):
                p = hit["passage"]
                st.markdown(f"**[{i}] {p['title']}**")
                st.write(p["text"])
                location = f"PDF page {p['page']}" if p["page"] else p["section"]
                st.caption(f"{p['source']} · {location} · Retrieval score {hit['score']:.3f}")
                if p["url"].startswith("https://www.cdc.gov/"):
                    st.link_button("Read the source", p["url"])
                elif p.get("restricted") and p.get("page") and p["url"].startswith("https://staibabussalamsula.ac.id/"):
                    st.link_button(f"Open PDF at page {p['page']}", p["url"] + f"#page={p['page']}")
            st.caption("The ranking score measures retrieval relevance. It is not confidence in medical accuracy.")


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "assistant":
            show_answer(message["answer"])
        else:
            st.write(message["text"])

prompt = None
if not st.session_state.messages:
    st.markdown("#### Try a question")
    options = (["What is asthma?", "What is diabetes mellitus?", "What is hypertension?"]
               if collection == "Gale encyclopedia" else
               ["How long should I wash my hands?", "Do antibiotics work on viruses?", "How much sleep do adults need?"])
    for number, (col, question) in enumerate(zip(st.columns(3), options)):
        if col.button(question, key=f"example_{number}", use_container_width=True, disabled=retriever is None):
            prompt = question
prompt = st.chat_input("Ask about the selected sources", max_chars=1200, disabled=retriever is None) or prompt
if prompt and retriever is not None:
    st.session_state.messages.append({"role": "user", "text": prompt})
    with st.chat_message("user"):
        st.write(prompt)
    started = time.perf_counter()
    with st.chat_message("assistant"):
        with st.spinner("Finding evidence…"):
            try:
                answer = answer_question(prompt, retriever, generator).to_dict()
            except Exception:
                answer = {"text": "The collection could not be searched. Please retry or switch to the starter collection.",
                          "status": "Search unavailable", "sources": [], "method": "Source excerpts", "notice": ""}
        show_answer(answer)
        st.caption(f"Completed in {time.perf_counter() - started:.2f}s")
    st.session_state.messages.append({"role": "assistant", "answer": answer})
    st.session_state.messages = st.session_state.messages[-20:]

if st.session_state.messages:
    st.download_button("Download conversation", json.dumps(st.session_state.messages, indent=2, ensure_ascii=False),
                       file_name="medibot-conversation.json", mime="application/json")

st.divider()
st.caption("Built by Ali Irtza · Evidence retrieval can miss relevant context. Verify the linked source before relying on an answer.")
