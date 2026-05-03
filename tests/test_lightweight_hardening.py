import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

os.environ.setdefault("OPENAI_API_KEY", "test-key")

from agentic_rag.query_intent import classify_turn
from agentic_rag.evidence_cache import (
    EvidenceCache,
    build_document_fingerprint,
    build_settings_fingerprint,
)
from agentic_rag.session_evidence_cache import SessionEvidenceCache
from agentic_rag.token_budget import build_paragraph_context
from api import InvokeRequest, invoke
from cli.agent_stream import render_stream_event


class QueryIntentTests(unittest.TestCase):
    def test_obvious_small_talk_is_local(self) -> None:
        intent = classify_turn("hi")

        self.assertEqual(intent.intent, "small_talk")
        self.assertIsNotNone(intent.reply)

    def test_document_like_short_question_stays_document_scoped(self) -> None:
        intent = classify_turn("deadline?")

        self.assertEqual(intent.intent, "document")
        self.assertIsNone(intent.reply)

    def test_help_turn_is_local(self) -> None:
        intent = classify_turn("what can you do?")

        self.assertEqual(intent.intent, "app_help")
        self.assertIn("active PDF", intent.reply or "")

    def test_api_small_talk_bypasses_document_requirement(self) -> None:
        response = invoke(InvokeRequest(question="hi"))

        self.assertEqual(response["citations"], [])
        self.assertEqual(response["metrics"]["total_tokens"], 0)
        self.assertIn("Upload", response["answer"])


class TokenBudgetTests(unittest.TestCase):
    def test_paragraph_context_respects_budget_and_preserves_ids(self) -> None:
        paragraphs = [
            {"id": 1, "display_id": "1.0", "text": "alpha " * 200},
            {"id": 2, "display_id": "2.0", "text": "beta " * 200},
        ]

        context, kept, budget = build_paragraph_context(
            paragraphs,
            total_budget_tokens=80,
            per_paragraph_budget_tokens=40,
        )

        self.assertLessEqual(budget["used_tokens"], budget["budget_tokens"])
        self.assertGreaterEqual(len(kept), 1)
        self.assertIn("PARAGRAPH 1.0", context)


class SessionEvidenceCacheTests(unittest.TestCase):
    def test_exact_repeat_hits_cache(self) -> None:
        cache = SessionEvidenceCache()
        cache.store(
            session_id="session-1",
            doc_id="doc-1",
            question="What is the deadline?",
            paragraphs=[{"id": 1, "display_id": "1.0", "text": "The deadline is 30 days."}],
            answer="The deadline is 30 days. (ID: 1.0)",
            citations=["1.0"],
        )

        result = cache.lookup("session-1", "doc-1", "What is the deadline?")

        self.assertIsNotNone(result)
        self.assertEqual(result["mode"], "exact")

    def test_document_switch_misses_cache(self) -> None:
        cache = SessionEvidenceCache()
        cache.store(
            session_id="session-1",
            doc_id="doc-1",
            question="What is the deadline?",
            paragraphs=[{"id": 1, "display_id": "1.0", "text": "The deadline is 30 days."}],
            answer="The deadline is 30 days. (ID: 1.0)",
            citations=["1.0"],
        )

        result = cache.lookup("session-1", "doc-2", "What is the deadline?")

        self.assertIsNone(result)


class DurableEvidenceCacheTests(unittest.TestCase):
    def _settings(self, *, max_depth: int = 2) -> dict:
        return build_settings_fingerprint(
            max_pages=500,
            max_depth=max_depth,
            num_chunks=20,
            max_selected_per_depth=4,
            max_children_per_chunk=6,
        )

    def _store_entry(self, cache: EvidenceCache, document_fingerprint: dict, settings_fingerprint: dict) -> None:
        cache.store(
            doc_id="doc-1",
            question="What is the discovery deadline?",
            document_fingerprint=document_fingerprint,
            settings_fingerprint=settings_fingerprint,
            paragraphs=[{"id": 1, "display_id": "1.0", "text": "Discovery closes after 30 days."}],
            answer="Discovery closes after 30 days. (ID: 1.0)",
            citations=["1.0"],
            selected_paths=["1.0"],
            scratchpad_summary="Selected discovery deadline evidence.",
            session_id="session-1",
        )

    def test_exact_repeat_hits_persisted_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            document_fingerprint = build_document_fingerprint(url="https://example.test/doc.pdf", local_pdf=None)
            settings_fingerprint = self._settings()
            EvidenceCache(cache_dir=Path(tmp_dir)).store(
                doc_id="doc-1",
                question="What is the discovery deadline?",
                document_fingerprint=document_fingerprint,
                settings_fingerprint=settings_fingerprint,
                paragraphs=[{"id": 1, "display_id": "1.0", "text": "Discovery closes after 30 days."}],
                answer="Discovery closes after 30 days. (ID: 1.0)",
                citations=["1.0"],
                selected_paths=["1.0"],
                scratchpad_summary="Selected discovery deadline evidence.",
            )

            result = EvidenceCache(cache_dir=Path(tmp_dir)).lookup(
                doc_id="doc-1",
                question="What is the discovery deadline?",
                document_fingerprint=document_fingerprint,
                settings_fingerprint=settings_fingerprint,
            )

        self.assertEqual(result["status"], "hit")
        self.assertEqual(result["mode"], "exact")
        self.assertEqual(result["entry"]["answer"], "Discovery closes after 30 days. (ID: 1.0)")

    def test_changed_settings_mark_cache_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            cache = EvidenceCache(cache_dir=Path(tmp_dir))
            document_fingerprint = build_document_fingerprint(url="https://example.test/doc.pdf", local_pdf=None)
            self._store_entry(cache, document_fingerprint, self._settings(max_depth=2))

            result = cache.lookup(
                doc_id="doc-1",
                question="What is the discovery deadline?",
                document_fingerprint=document_fingerprint,
                settings_fingerprint=self._settings(max_depth=3),
            )

        self.assertEqual(result["status"], "stale")
        self.assertEqual(result["reason"], "settings_fingerprint")

    def test_changed_local_pdf_marks_cache_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            pdf_path = Path(tmp_dir) / "doc.pdf"
            pdf_path.write_bytes(b"first")
            cache = EvidenceCache(cache_dir=Path(tmp_dir) / "cache")
            settings_fingerprint = self._settings()
            original_fingerprint = build_document_fingerprint(url=None, local_pdf=str(pdf_path))
            self._store_entry(cache, original_fingerprint, settings_fingerprint)

            pdf_path.write_bytes(b"changed document content")
            changed_fingerprint = build_document_fingerprint(url=None, local_pdf=str(pdf_path))
            result = cache.lookup(
                doc_id="doc-1",
                question="What is the discovery deadline?",
                document_fingerprint=changed_fingerprint,
                settings_fingerprint=settings_fingerprint,
            )

        self.assertEqual(result["status"], "stale")
        self.assertEqual(result["reason"], "document_fingerprint")

    def test_related_followup_requires_strong_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            cache = EvidenceCache(cache_dir=Path(tmp_dir), related_threshold=0.6)
            document_fingerprint = build_document_fingerprint(url="https://example.test/doc.pdf", local_pdf=None)
            settings_fingerprint = self._settings()
            self._store_entry(cache, document_fingerprint, settings_fingerprint)

            strong = cache.lookup(
                doc_id="doc-1",
                question="Tell me about the discovery deadline",
                document_fingerprint=document_fingerprint,
                settings_fingerprint=settings_fingerprint,
            )
            weak = cache.lookup(
                doc_id="doc-1",
                question="Explain venue transfer rules",
                document_fingerprint=document_fingerprint,
                settings_fingerprint=settings_fingerprint,
            )

        self.assertEqual(strong["status"], "warm_start")
        self.assertEqual(weak["status"], "fallback")


class CacheEventRenderingTests(unittest.TestCase):
    def test_cache_stale_and_fallback_events_render(self) -> None:
        output = StringIO()
        with redirect_stdout(output):
            render_stream_event({"type": "cache", "status": "stale", "reason": "settings_fingerprint"})
            render_stream_event({"type": "cache", "status": "fallback", "score": 0.25})

        rendered = output.getvalue()
        self.assertIn("stale", rendered)
        self.assertIn("weak related match", rendered)


if __name__ == "__main__":
    unittest.main()

