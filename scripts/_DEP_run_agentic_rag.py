#!/usr/bin/env python3
"""
Simple runner script for the Agentic RAG pipeline.
Run this from the project root: python run_agentic_rag.py
"""

import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from agentic_rag.main import run_sample


def main():
    """Run the Agentic RAG pipeline with a sample query."""
    print("🚀 Agentic RAG Pipeline")
    print("=" * 50)
    
    question = "What are the requirements for filing a motion to compel discovery, including formatting and signatures?"
    url = "https://www.uspto.gov/sites/default/files/documents/tbmp-Master-June2024.pdf"
    
    print(f"Question: {question}")
    print(f"Document: {url}")
    print(f"Max Pages: 920 (enforced)")
    print("\nStarting pipeline...\n")
    
    try:
        result = run_sample(question, url=url, max_pages=500)  # Explicitly enforce max_pages limit
        print(f"\n✅ Pipeline completed!")
        print("\n--- Final Answer ---")
        print(result["final_answer_result"].get("answer", "<no answer>"))
        citations = result["final_answer_result"].get("citations", [])
        if citations:
            print("\nCitations (paragraph IDs):", ", ".join(map(str, citations)))
        else:
            print("\nCitations (paragraph IDs): <none>")
        print(f"Faithfulness: {result['summary']['faithfulness_check']}")
        print(f"Answer Relevance: {result['summary']['answer_relevance_score']:.2f}")
        print(f"Retrieval Relevance: {result['summary']['retrieval_relevance_score']:.2f}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
