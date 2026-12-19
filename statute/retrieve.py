"""Retrieval for the RAG mode: BM25 keyword search plus cross-reference expansion.

Standard library only. The steps:
1. Score every section against the question with BM25 (heading + text).
2. Keep the top k sections that match at all.
3. Add their neighbours, because statutes only make sense together:
   - definitions sections (they apply everywhere),
   - sections the hits refer to (e.g. §12-1-102 -> §12-1-104 fees),
   - sections that refer to the hits (e.g. the §12-1-103 exemption refers to §12-1-102).
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .parser import Code, Section

STOPWORDS = {
    "a", "an", "and", "are", "at", "be", "by", "can", "do", "does", "for", "from", "how", "i",
    "if", "in", "is", "it", "me", "much", "my", "of", "on", "only", "or", "the", "to", "what",
    "when", "who", "with", "you", "your", "need", "should", "would", "will", "this", "that",
}
SUFFIXES = ("ing", "ed", "es", "e", "s")  # tiny stemmer: operate/operates/operating -> operat


def stem(word: str) -> str:
    for suffix in SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def tokens(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def bm25_scores(question: str, sections: list[Section], k1: float = 1.5, b: float = 0.75) -> list[float]:
    docs = [tokens(f"{s.heading} {s.text}") for s in sections]
    avg_len = sum(len(d) for d in docs) / len(docs)
    df = Counter(t for d in docs for t in set(d))
    n = len(docs)
    scores = []
    for doc in docs:
        tf = Counter(doc)
        score = 0.0
        for term in set(tokens(question)):
            if term not in tf:
                continue
            idf = math.log((n - df[term] + 0.5) / (df[term] + 0.5) + 1)
            score += idf * tf[term] * (k1 + 1) / (tf[term] + k1 * (1 - b + b * len(doc) / avg_len))
        scores.append(score)
    return scores


def retrieve(question: str, code: Code, k: int = 3) -> list[Section]:
    """Return the sections to put in the prompt, in document order. Empty if nothing matches."""
    sections = code.all_sections()
    scores = bm25_scores(question, sections)
    ranked = sorted((i for i, sc in enumerate(scores) if sc > 0), key=lambda i: -scores[i])
    hits = {sections[i].num for i in ranked[:k]}
    if not hits:
        return []

    picked = set(hits)
    for s in sections:
        if "definition" in s.heading.lower():
            picked.add(s.num)
        if s.num in hits:
            picked.update(r.target for r in s.refs if r.resolved)   # what the hits refer to
        if any(r.target in hits for r in s.refs):
            picked.add(s.num)                                      # what refers to the hits
    return [s for s in sections if s.num in picked]
