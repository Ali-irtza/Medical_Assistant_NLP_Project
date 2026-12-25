"""One flow: retrieve Gale evidence, generate an answer, validate its citations."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
import json
import logging
from pathlib import Path
import re
from typing import Callable

from .providers import ModelServiceError

ROOT = Path(__file__).resolve().parents[1]
STOP = set("a an the is are was were be been being do does did how what when why where which who to of in for on at by from and or with without can could would should i me my you your it its this that as about any have has much many more".split())
# Keep index normalization stable across existing cached Gale indexes.
ALIASES = {"washing": "wash", "washed": "wash", "hands": "hand", "antibiotics": "antibiotic", "viruses": "virus", "bacterial": "bacteria", "viral": "virus", "sleeping": "sleep", "adults": "adult", "hours": "hour", "prescribed": "prescription", "medicines": "medicine", "long": "duration", "sharing": "share", "leftover": "later"}


@dataclass(frozen=True)
class Passage:
    id: str
    title: str
    text: str
    source: str
    url: str = ""
    page: int | None = None


@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float


@dataclass(frozen=True)
class Citation:
    number: int
    title: str
    page: int | None
    url: str


@dataclass
class Answer:
    text: str
    status: str
    citations: list[Citation] = field(default_factory=list)
    search_query: str = ""

    def to_dict(self):
        return asdict(self)


def tokens(text: str) -> list[str]:
    return [ALIASES.get(t, t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def chunk_text(text: str, size: int = 1000, overlap: int = 150) -> list[str]:
    if size <= overlap or overlap < 0:
        raise ValueError("Chunk size must exceed nonnegative overlap")
    text = re.sub(r"\s+", " ", text).strip()
    chunks = []
    for start in range(0, len(text), size - overlap):
        chunks.append(text[start:start + size])
        if start + size >= len(text):
            break
    return chunks


def scope_response(question: str) -> Answer | None:
    q = question.casefold().replace("’", "'")
    educational = bool(re.match(r"^(what (is|are|causes)|define|explain|tell me about)\b", q))
    urgent = r"\b(can't breathe|cannot breathe|struggling to breathe|severe bleeding|overdose|kill myself)\b"
    if not educational and (re.search(urgent, q) or re.search(r"\b(i|i'm|my|someone).{0,45}\b(chest pain|stroke)\b", q)):
        return Answer("If someone may be in immediate danger, contact local emergency services now or go to the nearest emergency department. MediBot cannot assess urgent symptoms.", "safety")
    if re.search(r"\b(diagnose me|diagnose my|what disease do i have|do i have|prescribe|dosage|what dose|how many pills|which medicine should i|what medication should i)\b", q):
        return Answer("I can explain general medical information from the encyclopedia, but I cannot diagnose you, choose a medicine or determine a dose. A qualified healthcare professional can assess your situation.", "safety")
    if re.search(r"\b(copy|reproduce|quote|verbatim).{0,30}\b(full|entire|chapter|pages?)\b|\bfull text of\b", q):
        return Answer("I can explain a topic in my own words and cite the relevant pages, but I cannot reproduce full encyclopedia pages or chapters.", "safety")
    return None


def validate_generated(raw: str, hits: list[Hit]) -> tuple[str, list[int]] | None:
    if not isinstance(raw, str):
        raise ValueError("empty_response")
    raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip(), flags=re.I)
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("invalid_json")
    if data.get("answerable") is False:
        return None
    text, refs = data.get("answer"), data.get("citations")
    if not isinstance(text, str) or not text.strip() or len(text.split()) > 160:
        raise ValueError("invalid_answer_length")
    if not isinstance(refs, list) or not refs or any(type(n) is not int or not 1 <= n <= len(hits) for n in refs):
        raise ValueError("invalid_citations")
    # The structured IDs are authoritative. Render absent markers here and
    # normalize grouped markers; reject explicit references that conflict.
    text = re.sub(r"\[(\d+(?:\s*,\s*\d+)+)\]",
                  lambda m: " ".join(f"[{n}]" for n in re.findall(r"\d+", m.group(1))), text)
    inline = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
    if inline and inline != set(refs):
        raise ValueError("citation_mismatch")
    if not inline:
        text = text.strip() + " " + " ".join(f"[{n}]" for n in dict.fromkeys(refs))
    # Keep source copying bounded without rejecting ordinary short medical phrases.
    words = re.findall(r"\w+", text.casefold())
    copied_positions = set()
    for hit in hits:
        source = re.findall(r"\w+", hit.passage.text.casefold())
        for block in SequenceMatcher(None, source, words, autojunk=False).get_matching_blocks():
            if block.size >= 5:
                copied_positions.update(range(block.b, block.b + block.size))
    if len(copied_positions) > 25:
        raise ValueError("paraphrase_required")
    return text.strip(), list(dict.fromkeys(refs))


def public_citations(hits: list[Hit], numbers: list[int]) -> list[Citation]:
    return [Citation(number, hits[number - 1].passage.title,
                     hits[number - 1].passage.page, hits[number - 1].passage.url)
            for number in numbers]


def contextual_query(question: str, previous_question: str) -> str:
    followup = re.search(r"\b(it|its|this condition|that condition|their)\b", question, re.I)
    if previous_question and (followup or re.match(r"^(and |what about |symptoms\b|treatment\b)", question, re.I)):
        return previous_question + " " + question
    return question


def answer_question(question: str, retriever, generate: Callable | None, *, previous_question: str = "") -> Answer:
    question = question.strip()
    if not question or len(question) > 1200:
        return Answer("Please enter a medical question of up to 1,200 characters.", "invalid_question")
    guarded = scope_response(question)
    if guarded:
        return guarded
    if generate is None:
        return Answer("MediBot's AI connection has not been configured yet. The owner needs to finish model setup before answers can be generated.", "needs_setup")
    query = contextual_query(question, previous_question)
    try:
        hits = retriever.search(query, k=3)
    except Exception:
        return Answer("I couldn't search the encyclopedia just now. Please try again shortly.", "retrieval_failed")
    if not hits:
        return Answer("I couldn't find enough relevant information in the encyclopedia to answer that reliably. Please rephrase the question or name the medical topic more specifically.", "no_evidence", search_query=query)
    feedback = ""
    for attempt in range(2):
        try:
            raw = generate(question, hits, feedback=feedback)
        except ModelServiceError as exc:
            messages = {
                "authentication": "Groq rejected the token. The owner needs to check the deployment token.",
                "permission": "Groq denied inference access. The owner needs to check the API key and model access.",
                "credits": "Groq reports insufficient inference credits. The owner needs to check the account's inference balance.",
                "rate_limit": "Groq's request limit was reached. Please try again later.",
                "model": "Groq could not serve the configured model. The owner needs to check GROQ_MODEL.",
                "request": "Groq could not process this request. Please try a shorter question; the owner may need to check model settings.",
                "context": "This question and its evidence exceed Groq's request limit. Please start a new chat and ask a shorter question.",
            }
            return Answer(messages.get(exc.code, "The AI service is unavailable right now. Please try again later."), "generation_failed", search_query=query)
        except Exception:
            return Answer("The AI service is unavailable right now, so I couldn't generate an answer. Please try again later.", "generation_failed", search_query=query)
        try:
            validated = validate_generated(raw, hits)
            if validated is None:
                return Answer("The retrieved passages don't provide enough support for a reliable answer. Please make the question more specific.", "no_evidence", search_query=query)
            text, refs = validated
            return Answer(text, "answered", public_citations(hits, refs), query)
        except (ValueError, TypeError, AttributeError) as exc:
            hints = {
                "invalid_answer_length": "Use a nonempty answer under 120 words.",
                "invalid_citations": "Citations must be a nonempty array of valid integer evidence IDs.",
                "citation_mismatch": "Return plain answer text without inline citation markers; select valid integer evidence IDs in citations.",
                "paraphrase_required": "Rewrite in your own words in 60-90 words. Avoid any sequence of five words copied from the evidence; keep necessary medical names.",
            }
            code = str(exc) if str(exc) in hints else "invalid_json"
            logging.getLogger(__name__).warning("MediBot answer validation: %s (attempt %d)", code, attempt + 1)
            feedback = "The previous reply failed validation. " + hints.get(code, "Return only the required JSON object.")
    return Answer("I couldn't produce a reliably cited answer from these passages. Please rephrase your question and try again.", "generation_failed", search_query=query)
