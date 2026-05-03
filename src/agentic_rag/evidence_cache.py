import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


CACHE_SCHEMA_VERSION = 1
DEFAULT_RELATED_THRESHOLD = 0.65

_STOPWORDS = {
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
    "your",
    "about",
    "into",
    "from",
    "when",
    "where",
    "which",
}


def question_terms(text: str) -> set[str]:
    return {
        term
        for term in re.findall(r"[a-zA-Z0-9]{3,}", text.lower())
        if term not in _STOPWORDS
    }


def normalize_question(text: str) -> str:
    return " ".join(re.findall(r"[a-zA-Z0-9]+", text.lower()))


def _stable_hash(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha1(encoded.encode("utf-8")).hexdigest()


def _file_metadata(path: Optional[Path]) -> Optional[Dict[str, Any]]:
    if path is None or not path.exists() or not path.is_file():
        return None
    stat = path.stat()
    return {
        "path": str(path.resolve()),
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
    }


def build_document_fingerprint(
    *,
    url: Optional[str],
    local_pdf: Optional[str],
    cached_pdf_path: Optional[Path] = None,
) -> Dict[str, Any]:
    if local_pdf:
        path = Path(local_pdf)
        return {
            "source_type": "local_pdf",
            "source": str(path.resolve()) if path.exists() else str(path),
            "file": _file_metadata(path),
        }

    return {
        "source_type": "url",
        "source": url or "",
        "cached_file": _file_metadata(cached_pdf_path),
    }


def build_settings_fingerprint(
    *,
    max_pages: int,
    max_depth: int,
    num_chunks: int,
    max_selected_per_depth: int,
    max_children_per_chunk: int,
) -> Dict[str, Any]:
    return {
        "max_pages": max_pages,
        "max_depth": max_depth,
        "num_chunks": num_chunks,
        "max_selected_per_depth": max_selected_per_depth,
        "max_children_per_chunk": max_children_per_chunk,
    }


class EvidenceCache:
    def __init__(
        self,
        cache_dir: Path = Path("data") / "cache",
        related_threshold: float = DEFAULT_RELATED_THRESHOLD,
        max_entries: int = 128,
    ) -> None:
        self.cache_dir = cache_dir
        self.related_threshold = related_threshold
        self.max_entries = max_entries

    def lookup(
        self,
        *,
        doc_id: str,
        question: str,
        document_fingerprint: Dict[str, Any],
        settings_fingerprint: Dict[str, Any],
    ) -> Dict[str, Any]:
        payload = self._read(doc_id)
        if payload is None:
            return self._miss()

        if payload.get("version") != CACHE_SCHEMA_VERSION:
            return self._stale("schema_version")

        if payload.get("document_fingerprint") != document_fingerprint:
            return self._stale("document_fingerprint")

        if payload.get("settings_fingerprint") != settings_fingerprint:
            return self._stale("settings_fingerprint")

        entries = payload.get("entries", [])
        if not isinstance(entries, list) or not entries:
            return self._miss()

        normalized = normalize_question(question)
        terms = question_terms(question)
        best: tuple[float, Dict[str, Any]] | None = None

        for entry in reversed(entries):
            if entry.get("question_signature") == normalized:
                return {
                    "status": "hit",
                    "mode": "exact",
                    "score": 1.0,
                    "entry": entry,
                    "paragraphs": len(entry.get("paragraphs", [])),
                }

            entry_terms = set(entry.get("question_terms", []))
            if not terms or not entry_terms:
                continue
            score = len(terms & entry_terms) / max(len(terms), 1)
            if best is None or score > best[0]:
                best = (score, entry)

        if best is None:
            return self._miss()

        score, entry = best
        if score < self.related_threshold:
            return {
                "status": "fallback",
                "mode": "related",
                "score": score,
                "paragraphs": len(entry.get("paragraphs", [])),
                "reason": "related_match_below_threshold",
            }

        return {
            "status": "warm_start",
            "mode": "related",
            "score": score,
            "entry": entry,
            "paragraphs": len(entry.get("paragraphs", [])),
        }

    def store(
        self,
        *,
        doc_id: str,
        question: str,
        document_fingerprint: Dict[str, Any],
        settings_fingerprint: Dict[str, Any],
        paragraphs: List[Dict[str, Any]],
        answer: str,
        citations: List[Any],
        selected_paths: List[str],
        scratchpad_summary: str,
        session_id: Optional[str] = None,
    ) -> None:
        if not paragraphs:
            return

        payload = self._read(doc_id)
        if not self._payload_matches(payload, document_fingerprint, settings_fingerprint):
            payload = {
                "version": CACHE_SCHEMA_VERSION,
                "doc_id": doc_id,
                "document_fingerprint": document_fingerprint,
                "document_fingerprint_hash": _stable_hash(document_fingerprint),
                "settings_fingerprint": settings_fingerprint,
                "settings_fingerprint_hash": _stable_hash(settings_fingerprint),
                "entries": [],
            }

        entries = payload.setdefault("entries", [])
        signature = normalize_question(question)
        entry = {
            "question": question,
            "question_signature": signature,
            "question_terms": sorted(question_terms(question)),
            "paragraphs": list(paragraphs),
            "answer": answer,
            "citations": list(citations),
            "selected_paths": list(selected_paths),
            "scratchpad_summary": scratchpad_summary,
            "session_id": session_id,
            "created_at": time.time(),
        }

        entries[:] = [old for old in entries if old.get("question_signature") != signature]
        entries.append(entry)
        del entries[:-self.max_entries]
        self._write(doc_id, payload)

    def _payload_matches(
        self,
        payload: Optional[Dict[str, Any]],
        document_fingerprint: Dict[str, Any],
        settings_fingerprint: Dict[str, Any],
    ) -> bool:
        if not payload:
            return False
        return (
            payload.get("version") == CACHE_SCHEMA_VERSION
            and payload.get("document_fingerprint") == document_fingerprint
            and payload.get("settings_fingerprint") == settings_fingerprint
        )

    def _read(self, doc_id: str) -> Optional[Dict[str, Any]]:
        path = self._path(doc_id)
        if not path.exists():
            return None
        try:
            with path.open("r", encoding="utf-8") as cache_file:
                payload = json.load(cache_file)
        except (OSError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) else None

    def _write(self, doc_id: str, payload: Dict[str, Any]) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self._path(doc_id)
        temp_path = path.with_suffix(".tmp")
        with temp_path.open("w", encoding="utf-8") as cache_file:
            json.dump(payload, cache_file, indent=2, sort_keys=True)
        temp_path.replace(path)

    def _path(self, doc_id: str) -> Path:
        safe_doc_id = re.sub(r"[^a-zA-Z0-9_.-]", "_", doc_id)
        return self.cache_dir / f"{safe_doc_id}_evidence.json"

    def _miss(self) -> Dict[str, Any]:
        return {"status": "miss", "mode": "none", "score": 0.0, "paragraphs": 0}

    def _stale(self, reason: str) -> Dict[str, Any]:
        return {"status": "stale", "mode": "none", "score": 0.0, "paragraphs": 0, "reason": reason}


evidence_cache = EvidenceCache()
