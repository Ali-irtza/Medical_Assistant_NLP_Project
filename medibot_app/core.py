"""Offline retrieval, evidence formatting and answer validation.

BM25 scores are ranking signals, not probabilities of factual correctness.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field, replace
import json
import math
from pathlib import Path
import re
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
STOP = set("a an the is are was were be been being do does did how what when why where which who to of in for on at by from and or with without can could would should i me my you your it its this that as about any have has much many more".split())
ALIASES = {"washing": "wash", "washed": "wash", "hands": "hand", "antibiotics": "antibiotic", "viruses": "virus", "bacterial": "bacteria", "viral": "virus", "sleeping": "sleep", "adults": "adult", "hours": "hour", "prescribed": "prescription", "medicines": "medicine", "long": "duration", "sharing": "share", "leftover": "later"}


@dataclass(frozen=True)
class Passage:
    id: str
    title: str
    text: str
    source: str
    url: str = ""
    section: str = ""
    page: int | None = None  # one-based PDF page; web passages have no page number
    reviewed: str = ""
    restricted: bool = False
    preview: str = ""


@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float


@dataclass
class Answer:
    text: str
    status: str
    sources: list[Hit] = field(default_factory=list)
    method: str = "Source excerpts"
    notice: str = ""

    def to_dict(self):
        return asdict(self)


def tokens(text: str) -> list[str]:
    return [ALIASES.get(t, t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def load_passages(path: Path | None = None) -> list[Passage]:
    raw = json.loads((path or ROOT / "data/demo_sources.json").read_text(encoding="utf-8"))
    passages = [Passage(**item) for item in raw]
    if not passages or len({p.id for p in passages}) != len(passages):
        raise ValueError("Knowledge collection is empty or contains duplicate passage IDs")
    if any(not p.text.strip() or not p.source.strip() for p in passages):
        raise ValueError("Every passage needs text and a source")
    return passages


class BM25Retriever:
    """Small, deterministic lexical baseline; no downloads or credentials."""
    def __init__(self, passages: list[Passage]):
        if not passages:
            raise ValueError("At least one passage is required")
        self.passages = passages
        self.documents = [Counter(tokens(p.title + " " + p.title + " " + p.text)) for p in passages]
        self.lengths = [sum(d.values()) for d in self.documents]
        self.average = sum(self.lengths) / len(self.lengths)
        self.df = Counter(t for d in self.documents for t in d)

    def search(self, question: str, k: int = 3) -> list[Hit]:
        query = set(tokens(question))
        hits = []
        for p, counts, size in zip(self.passages, self.documents, self.lengths):
            score = 0.0
            for token in query & counts.keys():
                freq = counts[token]
                inverse = math.log(1 + (len(self.documents) - self.df[token] + .5) / (self.df[token] + .5))
                score += inverse * freq * 2.5 / (freq + 1.5 * (.25 + .75 * size / self.average))
            if score >= .6:
                hits.append(Hit(p, round(score, 4)))
        ranked = sorted(hits, key=lambda hit: (-hit.score, hit.passage.id))
        if not ranked:
            return []
        # Suppress weak secondary matches that share only a generic query term.
        cutoff = max(.6, ranked[0].score * .5)
        return [hit for hit in ranked if hit.score >= cutoff][:max(0, k)]


def scope_response(question: str) -> Answer | None:
    """Conservative routing heuristics, not medical triage or a safety guarantee."""
    q = question.casefold().replace("’", "'")
    if re.search(r"\b(chest pain|can't breathe|cannot breathe|trouble breathing|severe bleeding|overdose|stroke|suicid\w*|kill myself)\b", q):
        return Answer("If someone may be in immediate danger, contact local emergency services now or go to the nearest emergency department. This educational demo cannot assess urgent symptoms.", "Urgent care")
    if re.search(r"\b(diagnos\w*|prescribe\w*|dosage|dose|how many pills|what (?:medicine|medication) should i|should i take|i have|my symptoms|my child|my baby)\b", q):
        return Answer("MediBot covers general health information. It cannot diagnose symptoms, choose a medicine or determine a dose. A qualified healthcare professional can assess your situation. You can ask a general question about the included sources.", "Outside scope")
    return None


def validate_generated(raw: str, count: int) -> tuple[str, list[int]]:
    """Reject malformed JSON and references that do not exist in retrieved context."""
    data = json.loads(raw)
    text, refs = data.get("answer"), data.get("citations")
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 5000:
        raise ValueError("Invalid answer")
    if not isinstance(refs, list) or not refs or any(type(n) is not int or n < 1 or n > count for n in refs):
        raise ValueError("Invalid citation IDs")
    if not any(re.search(rf"\[{n}\]", text) for n in refs):
        raise ValueError("Missing inline reference")
    inline = [int(n) for n in re.findall(r"\[(\d+)\]", text)]
    if set(inline) != set(refs):
        raise ValueError("Inline references do not match citation list")
    return text.strip(), list(dict.fromkeys(refs))


def answer_question(question: str, retriever, generate: Callable | None = None) -> Answer:
    question = question.strip()
    if not question:
        return Answer("Enter a question to search the collection.", "Empty question")
    if len(question) > 1200:
        return Answer("Please shorten the question to 1,200 characters.", "Question too long")
    guarded = scope_response(question)
    if guarded:
        return guarded
    hits = retriever.search(question, k=3)
    if not hits:
        return Answer("I couldn't find sufficient evidence in this collection. " + getattr(retriever, "scope_hint", "Try a question about hand hygiene, antibiotic use or sleep, or consult a reliable source for another topic."), "No evidence")
    restricted = any(hit.passage.restricted for hit in hits)
    public_hits = hits
    if restricted:
        # A result exports at most 24 words of book preview across all citations.
        remaining = 24
        public_hits = []
        for hit in hits:
            words = (hit.passage.preview or hit.passage.text).split()
            allowance = min(8, remaining)
            preview = " ".join(words[:allowance]) + (" …" if len(words) > allowance else "")
            public_hits.append(Hit(replace(hit.passage, text=preview, preview=""), hit.score))
            remaining -= allowance
        excerpt = Answer("Found encyclopedia references for this question. Inspect the brief previews and PDF page links below.",
                         "References found", public_hits, "Gale reference search")
    else:
        excerpt = Answer(hits[0].passage.text + " [1]", "Evidence found", hits)
    if generate is not None:
        try:
            text, refs = validate_generated(generate(question, hits), len(hits))
            if restricted:
                if len(text.split()) > 140:
                    raise ValueError("Generated explanation is too long")
                # Generated explanations must paraphrase, rather than return long book quotations.
                output_words = re.findall(r"\w+", text.casefold())
                source_words = [re.findall(r"\w+", h.passage.text.casefold()) for h in hits]
                source_phrases = {tuple(words[i:i + 8]) for words in source_words for i in range(max(0, len(words) - 7))}
                if any(tuple(output_words[i:i + 8]) in source_phrases for i in range(max(0, len(output_words) - 7))):
                    raise ValueError("Generated explanation repeats a long source phrase")
            excerpt = Answer(text, "Evidence found", public_hits, "Hugging Face synthesis",
                             "Citations identify retrieved passages; they do not prove every generated claim is supported.")
        except Exception:
            excerpt.notice = "The generation service could not return a valid cited response. Showing the available source references instead."
    return excerpt
