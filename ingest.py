#!/usr/bin/env python3
"""
PDF Ingestion Script using LangChain and Chroma Vector Database.

Features:
- Loads a PDF file using LangChain's PyPDFLoader.
- Splits the PDF into chunks of 500 characters with 50 characters overlap
  using RecursiveCharacterTextSplitter.
- Converts the text chunks into vector embeddings.
- Stores the vector embeddings locally in a Chroma vector database folder called 'db'.
- Prints detailed statistics including the total number of chunks created.
"""

import argparse
import glob
import os
import shutil
import sys
import time
import warnings
from typing import List

# Suppress deprecation and library warnings for clean CLI output
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=UserWarning)

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# LangChain Imports
try:
    from langchain_community.document_loaders import PyPDFLoader
except ImportError:
    print("Error: 'langchain-community' or 'pypdf' is missing. Please run: pip install langchain-community pypdf")
    sys.exit(1)

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:
    try:
        from langchain.text_splitter import RecursiveCharacterTextSplitter
    except ImportError:
        print("Error: 'langchain-text-splitters' is missing. Please run: pip install langchain-text-splitters")
        sys.exit(1)

try:
    from langchain_chroma import Chroma
except ImportError:
    try:
        from langchain_community.vectorstores import Chroma
    except ImportError:
        print("Error: 'langchain-chroma' or 'chromadb' is missing. Please run: pip install langchain-chroma chromadb")
        sys.exit(1)

from langchain_core.embeddings import Embeddings


class OnnxChromaEmbedder(Embeddings):
    """Offline embeddings using Chroma's built-in ONNX all-MiniLM-L6-v2 model."""

    def __init__(self):
        import chromadb.utils.embedding_functions as ef
        self._fn = ef.DefaultEmbeddingFunction()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._fn(texts)

    def embed_query(self, text: str) -> List[float]:
        return self._fn([text])[0]


class RetryingGeminiEmbedder(Embeddings):
    """Gemini embeddings wrapper with exponential backoff for 429 rate limits."""

    def __init__(self, model: str = "models/gemini-embedding-001", api_key: str = None):
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
        self._inner = GoogleGenerativeAIEmbeddings(model=model, google_api_key=api_key)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        results = []
        batch_size = 50
        total_batches = (len(texts) + batch_size - 1) // batch_size
        for idx in range(0, len(texts), batch_size):
            batch = texts[idx:idx + batch_size]
            current_batch = (idx // batch_size) + 1
            retries = 8
            for attempt in range(retries):
                try:
                    res = self._inner.embed_documents(batch)
                    results.extend(res)
                    break
                except Exception as e:
                    err_str = str(e)
                    if ("429" in err_str or "RESOURCE_EXHAUSTED" in err_str) and attempt < retries - 1:
                        # Extract suggested retry delay from API error if present
                        import re
                        delay_match = re.search(r"retry in ([\d\.]+)s", err_str)
                        if delay_match:
                            wait_seconds = float(delay_match.group(1)) + 1.5
                        else:
                            wait_seconds = (attempt + 1) * 8
                        print(f"   [Rate limit reached on batch {current_batch}/{total_batches}] Backing off for {wait_seconds:.1f}s...")
                        time.sleep(wait_seconds)
                    else:
                        raise e
            time.sleep(0.3)
        return results

    def embed_query(self, text: str) -> List[float]:
        return self._inner.embed_query(text)


def get_embedding_function(provider: str = "auto") -> Embeddings:
    """Select and initialize the vector embeddings provider."""
    gemini_key = os.getenv("GEMINI_API_KEY")

    if provider == "local":
        print("Using local ONNX embeddings (all-MiniLM-L6-v2) - runs offline, no API key required.")
        return LocalChromaEmbeddings()

    if provider == "gemini" or (provider == "auto" and gemini_key):
        if not gemini_key:
            print("Warning: GEMINI_API_KEY not found in environment or .env. Falling back to local embeddings.")
            return LocalChromaEmbeddings()
        print("Using Google Generative AI Embeddings (models/gemini-embedding-001).")
        return RobustGeminiEmbeddings(model="models/gemini-embedding-001", api_key=gemini_key)

    print("Using local ONNX embeddings (all-MiniLM-L6-v2) - default local provider.")
    return LocalChromaEmbeddings()


def find_default_pdf() -> str:
    """Attempt to locate a PDF file in the current directory if not specified."""
    if os.path.exists("sample.pdf"):
        return "sample.pdf"
    
    pdf_files = glob.glob("*.pdf")
    if pdf_files:
        return pdf_files[0]
    return ""


def main():
    parser = argparse.ArgumentParser(
        description="Ingest a PDF file into a local Chroma vector database ('db') using LangChain."
    )
    parser.add_argument(
        "pdf_path",
        nargs="?",
        default=None,
        help="Path to the PDF file to ingest (default: 'sample.pdf' or first .pdf found)"
    )
    parser.add_argument(
        "--db-dir",
        default="db",
        help="Directory name to store the Chroma vector database (default: 'db')"
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=500,
        help="Chunk size in characters (default: 500)"
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=50,
        help="Chunk overlap in characters (default: 50)"
    )
    parser.add_argument(
        "--provider",
        choices=["local", "gemini", "auto"],
        default="local",
        help="Embedding provider: 'local' (default, fast & offline), 'gemini', or 'auto'"
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to existing database instead of creating a fresh index"
    )

    args = parser.parse_args()

    # Determine PDF path
    pdf_path = args.pdf_path
    if not pdf_path:
        pdf_path = find_default_pdf()

    if not pdf_path or not os.path.isfile(pdf_path):
        print("=" * 60)
        print("Error: No valid PDF file specified or found.")
        print("Usage: python ingest.py <path_to_pdf>")
        print("Example: python ingest.py sample.pdf")
        print("=" * 60)
        sys.exit(1)

    print("=" * 60)
    print("           PDF Vector Database Ingestion")
    print("=" * 60)
    print(f"Target PDF file : {pdf_path}")
    print(f"Target DB dir   : {args.db_dir}")
    print(f"Chunk size      : {args.chunk_size} characters")
    print(f"Chunk overlap   : {args.chunk_overlap} characters")
    print("-" * 60)

    # Clean existing database directory unless --append is specified
    if not args.append and os.path.exists(args.db_dir):
        print(f"Clearing previous database at '{args.db_dir}' for fresh ingestion...")
        shutil.rmtree(args.db_dir, ignore_errors=True)

    # Step 1: Load PDF using LangChain's PyPDFLoader
    print(f"\n[1/4] Loading PDF using LangChain's PyPDFLoader from: '{pdf_path}'...")
    loader = PyPDFLoader(pdf_path)
    documents = loader.load()
    print(f"      Successfully loaded {len(documents)} page(s) from '{pdf_path}'.")

    # Step 2: Split text into chunks using RecursiveCharacterTextSplitter
    print(f"\n[2/4] Splitting documents into chunks of {args.chunk_size} chars with {args.chunk_overlap} overlap...")
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        length_function=len,
        is_separator_regex=False,
    )
    chunks = text_splitter.split_documents(documents)

    # Required print statements showing how many chunks were created
    print("=" * 60)
    print(f">>> Total chunks created: {len(chunks)} <<<")
    print("=" * 60)

    if not chunks:
        print("Warning: No text chunks were extracted from the document. Exiting.")
        sys.exit(0)

    print(f"Preview of Chunk 1 (length {len(chunks[0].page_content)} chars):")
    preview = chunks[0].page_content.replace("\n", " ").strip()
    if len(preview) > 120:
        preview = preview[:117] + "..."
    print(f"  \"{preview}\"")
    print(f"Metadata: {chunks[0].metadata}")

    # Step 3: Initialize Embeddings
    print("\n[3/4] Initializing embeddings...")
    embeddings = get_embedding_function(provider=args.provider)

    # Detect dimension mismatch in existing db folder to prevent chromadb InvalidArgumentError
    if os.path.exists(args.db_dir):
        try:
            import chromadb
            client = chromadb.PersistentClient(path=args.db_dir)
            collections = client.list_collections()
            test_dim = len(embeddings.embed_query("health check"))
            for col in collections:
                sample = col.get(limit=1, include=["embeddings"])
                if sample and sample.get("embeddings") is not None and len(sample["embeddings"]) > 0:
                    existing_dim = len(sample["embeddings"][0])
                    if existing_dim != test_dim:
                        print(f"Notice: Detected dimension change in '{args.db_dir}' (existing: {existing_dim}, new: {test_dim}).")
                        print(f"        Clearing previous incompatible database at '{args.db_dir}'...")
                        client.delete_collection(col.name)
                        del client
                        shutil.rmtree(args.db_dir, ignore_errors=True)
                        break
        except Exception:
            pass

    # Step 4: Turn chunks into embeddings and store in Chroma vector database
    print(f"\n[4/4] Storing {len(chunks)} chunks into local Chroma vector database folder '{args.db_dir}'...")
    start_time = time.time()

    # Self-healing Chroma.from_documents call
    try:
        vector_db = Chroma.from_documents(
            documents=chunks,
            embedding=embeddings,
            persist_directory=args.db_dir,
        )
    except Exception as e:
        err_msg = str(e)
        if "dimension" in err_msg.lower() or "InvalidArgumentError" in type(e).__name__:
            print(f"\n[Auto-Recovery] Caught dimension conflict: {err_msg}")
            print(f"Resetting '{args.db_dir}' to match the new embedding dimension...")
            if os.path.exists(args.db_dir):
                shutil.rmtree(args.db_dir, ignore_errors=True)
            vector_db = Chroma.from_documents(
                documents=chunks,
                embedding=embeddings,
                persist_directory=args.db_dir,
            )
        else:
            raise e

    elapsed_time = time.time() - start_time
    total_stored = vector_db._collection.count() if hasattr(vector_db, "_collection") else len(chunks)

    print("-" * 60)
    print(f"Ingestion successful in {elapsed_time:.2f} seconds!")
    print(f"Total chunks stored in local Chroma database '{args.db_dir}': {total_stored}")
    print("=" * 60)


if __name__ == "__main__":
    main()
