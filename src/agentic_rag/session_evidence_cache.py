import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


def _terms(text: str) -> set[str]:
    return {
        term
        for term in re.findall(r"[a-zA-Z0-9]{3,}", text.lower())
        if term
        not in {
            "the",
            "and",
            "for",
            "with",
            "that",
            "this",
            "what",
            "how",
            "does",
            "are",
            "can",
            "you",
        }
    }


@dataclass
class CacheEntry:
    session_id: str
    doc_id: str
    question: str
    question_terms: set[str]
    paragraphs: List[Dict[str, Any]]
    answer: str
    citations: List[Any]


class SessionEvidenceCache:
    def __init__(self, max_entries: int = 64) -> None:
        self.max_entries = max_entries
        self._entries: List[CacheEntry] = []

    def lookup(self, session_id: Optional[str], doc_id: str, question: str) -> Optional[Dict[str, Any]]:
        if not session_id:
            return None

        query_terms = _terms(question)
        best: tuple[float, CacheEntry] | None = None
        for entry in reversed(self._entries):
            if entry.session_id != session_id or entry.doc_id != doc_id:
                continue
            if entry.question.strip().lower() == question.strip().lower():
                return {"mode": "exact", "entry": entry, "score": 1.0}
            if not query_terms or not entry.question_terms:
                continue
            overlap = len(query_terms & entry.question_terms) / max(len(query_terms), 1)
            if overlap >= 0.45 and (best is None or overlap > best[0]):
                best = (overlap, entry)

        if best is None:
            return None
        score, entry = best
        return {"mode": "related", "entry": entry, "score": score}

    def store(
        self,
        session_id: Optional[str],
        doc_id: str,
        question: str,
        paragraphs: List[Dict[str, Any]],
        answer: str,
        citations: List[Any],
    ) -> None:
        if not session_id or not paragraphs:
            return

        self._entries.append(
            CacheEntry(
                session_id=session_id,
                doc_id=doc_id,
                question=question,
                question_terms=_terms(question),
                paragraphs=list(paragraphs),
                answer=answer,
                citations=list(citations),
            )
        )
        if len(self._entries) > self.max_entries:
            self._entries = self._entries[-self.max_entries :]

    def clear_session(self, session_id: Optional[str]) -> None:
        if not session_id:
            return
        self._entries = [entry for entry in self._entries if entry.session_id != session_id]


session_evidence_cache = SessionEvidenceCache()

