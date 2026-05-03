import re
from dataclasses import dataclass


@dataclass(frozen=True)
class IntentResult:
    intent: str
    reply: str | None = None


_SMALL_TALK_REPLIES = {
    "hi": "Hi. Upload or select a PDF, then ask me a question about the document.",
    "hello": "Hello. I can search the active document and answer with citations.",
    "hey": "Hey. Ask a question about the active document when you're ready.",
    "thanks": "You're welcome.",
    "thank you": "You're welcome.",
}

_HELP_PATTERNS = (
    re.compile(r"^(what can you do|what do you do|help|how do i use this|how does this work)\??$", re.I),
)

_DOCUMENT_HINTS = re.compile(
    r"\b(page|section|chapter|paragraph|deadline|motion|claim|rule|citation|cite|"
    r"document|pdf|agreement|contract|policy|manual|opposition|discovery|filing)\b",
    re.I,
)


def classify_turn(question: str) -> IntentResult:
    """Conservatively intercept only obvious non-document turns."""
    normalized = " ".join(question.strip().lower().split())
    if not normalized:
        return IntentResult(intent="empty")

    if _DOCUMENT_HINTS.search(normalized):
        return IntentResult(intent="document")

    if normalized in _SMALL_TALK_REPLIES:
        return IntentResult(intent="small_talk", reply=_SMALL_TALK_REPLIES[normalized])

    if normalized.rstrip("!.") in _SMALL_TALK_REPLIES and len(normalized.split()) <= 3:
        key = normalized.rstrip("!.")
        return IntentResult(intent="small_talk", reply=_SMALL_TALK_REPLIES[key])

    for pattern in _HELP_PATTERNS:
        if pattern.match(normalized):
            return IntentResult(
                intent="app_help",
                reply=(
                    "I search the active PDF, narrow to relevant evidence, and answer with citations. "
                    "Use /upload <pdf> in chat, then ask a document question."
                ),
            )

    return IntentResult(intent="document")

