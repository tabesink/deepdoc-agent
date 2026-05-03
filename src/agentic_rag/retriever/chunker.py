from typing import Any, Dict, List

import nltk
from nltk.tokenize import sent_tokenize
from tqdm.auto import tqdm


def ensure_nltk() -> None:
    # punkt_tab is used in the notebook; download quietly if missing
    try:
        nltk.data.find("tokenizers/punkt")
    except LookupError:
        nltk.download("punkt", quiet=True)
    try:
        nltk.data.find("tokenizers/punkt_tab")
    except LookupError:
        nltk.download("punkt_tab", quiet=True)


def split_text_into_chunks(text: str, num_chunks: int = 20) -> List[Dict[str, Any]]:
    ensure_nltk()
    sentences = sent_tokenize(text)
    if not sentences:
        return []

    sentences_per_chunk = (len(sentences) + num_chunks - 1) // num_chunks

    chunks: List[Dict[str, Any]] = []
    desc = "Creating chunks" if len(sentences) > 500 else None
    for idx in tqdm(range(0, len(sentences), sentences_per_chunk), desc=desc):
        chunk_sentences = sentences[idx : idx + sentences_per_chunk]
        chunk_text = " ".join(chunk_sentences)
        chunks.append({"id": len(chunks), "text": chunk_text})

    print(f"Document split into {len(chunks)} chunks.")
    return chunks


