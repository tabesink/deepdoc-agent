from io import BytesIO
from pathlib import Path
from typing import Optional

import requests
from pypdf import PdfReader
from tqdm.auto import tqdm


def load_pdf_from_url(url: str, max_pages: int = 920) -> str:
    print(f"Downloading document from {url}...")
    try:
        response = requests.get(url)
        response.raise_for_status()
    except requests.exceptions.RequestException as exc:
        print(f"Error downloading file: {exc}")
        return ""

    pdf_file = BytesIO(response.content)
    return _extract_text_from_pdffile(pdf_file, max_pages=max_pages)


def load_pdf_from_path(path: str | Path, max_pages: int = 920) -> str:
    file_path = Path(path)
    if not file_path.exists():
        print(f"Error: File not found at {file_path}")
        return ""
    with open(file_path, "rb") as f:
        pdf_file = BytesIO(f.read())
    return _extract_text_from_pdffile(pdf_file, max_pages=max_pages)


def _extract_text_from_pdffile(pdf_file: BytesIO, max_pages: int) -> str:
    pdf_reader = PdfReader(pdf_file)
    num_pages_to_process = min(max_pages, len(pdf_reader.pages))
    print(f"Extracting text from {num_pages_to_process} pages...")
    full_text = ""
    for page in tqdm(pdf_reader.pages[:num_pages_to_process], desc="Extracting pages"):
        page_text: Optional[str] = page.extract_text()
        if page_text:
            full_text += page_text + "\n"
    return full_text


