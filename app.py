"""MediBot: ask, retrieve Gale evidence, generate an answer, inspect citations."""
import json
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from medibot_app.core import answer_question
from medibot_app.gale import ensure_gale_collection
from medibot_app.providers import make_generator

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=False)
st.set_page_config(page_title="MediBot", page_icon="✚", layout="centered")
st.markdown("""<style>
.block-container{max-width:900px;padding-top:2.4rem}
h1{letter-spacing:-.055rem}
[data-testid="stChatMessage"]{border:1px solid #e0e9ed;border-radius:14px}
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
def knowledge_base(source_config):
    return ensure_gale_collection()


if "messages" not in st.session_state:
    st.session_state.messages = []
    st.session_state.previous_question = ""

left, right = st.columns([4, 1], vertical_alignment="center")
left.title("MediBot")
if right.button("New chat", use_container_width=True):
    st.session_state.messages = []
    st.session_state.previous_question = ""
    st.rerun()
st.write("Ask a medical question. Get an answer grounded in the Gale encyclopedia.")
st.caption("Source: Gale, 3rd edition (2006). General information only, not personal diagnosis or prescriptions.")

token, model = setting("HF_TOKEN"), setting("HF_MODEL")
ready = bool(token)
retriever = None
if ready:
    try:
        with st.spinner("Preparing the encyclopedia…"):
            retriever = knowledge_base((ROOT / "data/gale_source.json").read_text())
    except Exception:
        st.error("The encyclopedia is temporarily unavailable. Please try again later.")
        ready = False
else:
    st.error("MediBot is waiting for its AI connection. The owner needs to finish model setup before chat is available.")


def display_answer(answer):
    st.markdown(answer["text"])
    if answer["citations"]:
        with st.expander("Sources"):
            for citation in answer["citations"]:
                st.markdown(f"**[{citation['number']}] {citation['title']}**")
                st.caption(f"The Gale Encyclopedia of Medicine · PDF page {citation['page']}")
                if citation["preview"]:
                    st.write(citation["preview"])
                if citation["url"].startswith("https://staibabussalamsula.ac.id/") and citation["page"]:
                    st.link_button(f"Open page {citation['page']}", citation["url"] + f"#page={citation['page']}")


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "assistant":
            display_answer(message["answer"])
        else:
            st.write(message["text"])

prompt = None
if not st.session_state.messages:
    questions = ["What is diabetes?", "What can cause a fever?", "What is asthma?"]
    for number, (column, question) in enumerate(zip(st.columns(3), questions)):
        if column.button(question, key=f"question_{number}", disabled=not ready, use_container_width=True):
            prompt = question
prompt = st.chat_input("Ask your question", max_chars=1200, disabled=not ready) or prompt
if prompt and retriever is not None:
    history = [{"role": m["role"], "content": m.get("text", m.get("answer", {}).get("text", ""))}
               for m in st.session_state.messages[-4:]]
    st.session_state.messages.append({"role": "user", "text": prompt})
    with st.chat_message("user"):
        st.write(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Reading the relevant passages and preparing your answer…"):
            generate = make_generator(token, model, history=history)
            answer = answer_question(prompt, retriever, generate,
                                     previous_question=st.session_state.previous_question).to_dict()
        display_answer(answer)
    if answer["status"] == "answered":
        st.session_state.previous_question = answer["citations"][0]["title"] if answer["citations"] else answer["search_query"]
    st.session_state.messages.append({"role": "assistant", "answer": answer})
    st.session_state.messages = st.session_state.messages[-20:]

st.caption("Your question and relevant passages are sent to the configured AI provider. Avoid sharing private health details. [Source code](https://github.com/Ali-irtza/Medical_Assistant_NLP_Project)")
