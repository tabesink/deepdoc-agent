import json
from pathlib import Path
from typing import List, Dict

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from tqdm.auto import tqdm
import requests
import nltk
from nltk.tokenize import sent_tokenize


class DocumentProcessor:
    def __init__(
        self,
        doc_id: str,
        url: str | None = None,
        local_pdf_path: Path | None = None,
        data_dir: Path = Path("data"),
        num_chunks: int = 20,  # Use num_chunks like notebook instead of chunk_size
        max_pages: int = 500,  # Enforce max page limit like notebook
    ) -> None:
        self.doc_id = doc_id
        self.url = url
        self.local_pdf_path = Path(local_pdf_path) if local_pdf_path else None
        self.data_dir = Path(data_dir)
        self.raw_dir = self.data_dir / "raw"
        self.processed_dir = self.data_dir / "processed"
        self.raw_pdf_path = self.raw_dir / f"{doc_id}.pdf"
        self.chunks_path = self.processed_dir / f"{doc_id}_chunks.json"
        self.num_chunks = num_chunks  # Store num_chunks instead of chunk_size
        self.max_pages = max_pages  # Store max pages limit

        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.processed_dir.mkdir(parents=True, exist_ok=True)

    def _download_pdf(self) -> Path:
        if self.raw_pdf_path.exists():
            print(f"PDF already exists at: {self.raw_pdf_path}")
            return self.raw_pdf_path
        if not self.url:
            raise ValueError("URL not provided for download.")
        print(f"Downloading document from {self.url}...")
        with open(self.raw_pdf_path, "wb") as f:
            response = requests.get(self.url, stream=True)
            total_size = int(response.headers.get("content-length", 0))
            for data in tqdm(response.iter_content(1024), total=max(total_size // 1024, 1), unit="KB"):
                f.write(data)
        return self.raw_pdf_path

    def _ensure_pdf_available(self) -> Path:
        if self.local_pdf_path and Path(self.local_pdf_path).exists():
            # Copy to raw folder if different
            if Path(self.local_pdf_path) != self.raw_pdf_path:
                self.raw_pdf_path.write_bytes(Path(self.local_pdf_path).read_bytes())
            print(f"Using local PDF at: {self.local_pdf_path}")
            return self.raw_pdf_path
        return self._download_pdf()

    def _split_text_into_chunks(self, text: str) -> List[Dict[str, any]]:
        """Use the notebook's sentence-aware chunking strategy."""
        # Download NLTK data if needed
        try:
            nltk.data.find("tokenizers/punkt")
        except LookupError:
            nltk.download("punkt", quiet=True)
        
        # Split into sentences first
        sentences = sent_tokenize(text)
        if not sentences:
            return []

        # Calculate how many sentences should go into each chunk on average
        sentences_per_chunk = (len(sentences) + self.num_chunks - 1) // self.num_chunks

        chunks = []
        desc = "Creating chunks" if len(sentences) > 500 else None
        for i in tqdm(range(0, len(sentences), sentences_per_chunk), desc=desc):
            chunk_sentences = sentences[i : i + sentences_per_chunk]
            chunk_text = " ".join(chunk_sentences)
            chunks.append({"id": len(chunks), "text": chunk_text})

        print(f"Document split into {len(chunks)} chunks.")
        return chunks

    def extract_chunks(self) -> List[Document]:
        if self.chunks_path.exists():
            print(f"Chunks already exist. Loading from {self.chunks_path}")
            with open(self.chunks_path, "r", encoding="utf-8") as f:
                return [Document(**doc) for doc in json.load(f)]

        pdf_path = self._ensure_pdf_available()
        print(f"Extracting and chunking {pdf_path.name}...")
        
        # Load all pages first, then limit to max_pages
        loader = PyPDFLoader(str(pdf_path))
        all_pages = loader.load()
        print(f"Total pages in PDF: {len(all_pages)}")
        
        # Enforce max_pages limit like the notebook
        pages_to_process = all_pages[:self.max_pages]
        print(f"Processing {len(pages_to_process)} pages (limited to max_pages={self.max_pages})")

        # Extract text from all pages
        full_text = ""
        for page in tqdm(pages_to_process, desc="Extracting text"):
            full_text += page.page_content + "\n"

        # Use notebook's chunking strategy
        chunk_dicts = self._split_text_into_chunks(full_text)
        
        # Convert to LangChain Document objects for compatibility
        chunks = [Document(page_content=chunk["text"], metadata={"id": chunk["id"]}) for chunk in chunk_dicts]

        with open(self.chunks_path, "w", encoding="utf-8") as f:
            json.dump([doc.dict() for doc in chunks], f, indent=2)
        return chunks

    def process(self) -> List[Document]:
        return self.extract_chunks()


