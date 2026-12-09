#!/usr/bin/env python3
"""
Question-Answering Script using LangChain LCEL and Chroma Vector Database.

Features:
- Loads the existing Chroma vector database from the 'db' folder.
- Creates a retriever fetching the top 3 most relevant chunks (k=3).
- Builds a LangChain LCEL chain:
    {"context": retriever | format_docs, "question": RunnablePassthrough()}
    | prompt
    | chat_model
    | StrOutputParser()
- Interactive terminal prompt allowing users to type questions directly.
- Also supports passing a question via command-line arguments.
"""

import argparse
import os
import sys
import warnings

# Ensure immediate terminal output without block buffering
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)

# Suppress deprecation and library warnings for clean terminal output
os.environ["PYTHONWARNINGS"] = "ignore"
warnings.filterwarnings("ignore")
try:
    from langchain_core._api.deprecation import LangChainDeprecationWarning
    warnings.filterwarnings("ignore", category=LangChainDeprecationWarning)
except ImportError:
    pass

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Verify LangChain and Chroma dependencies
try:
    from langchain_chroma import Chroma
except ImportError:
    try:
        from langchain_community.vectorstores import Chroma
    except ImportError:
        print("Error: 'langchain-chroma' or 'chromadb' is missing.")
        print("Please install requirements using: pip install -r requirements.txt")
        sys.exit(1)

try:
    from langchain_core.embeddings import Embeddings
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_core.runnables import RunnablePassthrough, RunnableLambda
    from langchain_core.output_parsers import StrOutputParser
    from langchain_core.runnables.history import RunnableWithMessageHistory
    from langchain_core.chat_history import InMemoryChatMessageHistory
except ImportError:
    print("Error: 'langchain-core' is missing.")
    print("Please install requirements using: pip install -r requirements.txt")
    sys.exit(1)

try:
    from langchain_google_genai import ChatGoogleGenerativeAI
except ImportError:
    print("Error: 'langchain-google-genai' is missing.")
    print("Please install requirements using: pip install -r requirements.txt")
    sys.exit(1)


class OnnxChromaEmbedder(Embeddings):
    """Offline embeddings using Chroma's built-in ONNX all-MiniLM-L6-v2 model (384 dims)."""

    def __init__(self):
        import chromadb.utils.embedding_functions as ef
        self._fn = ef.DefaultEmbeddingFunction()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._fn(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._fn([text])[0]


def resolve_embedder(db_dir: str = "db") -> Embeddings:
    """Inspect the stored Chroma collection dimension and return the matching embedder."""
    # Check collection dimension in db
    if os.path.exists(db_dir):
        try:
            import chromadb
            client = chromadb.PersistentClient(path=db_dir)
            collections = client.list_collections()
            for col in collections:
                sample = col.get(limit=1, include=["embeddings"])
                if sample and sample.get("embeddings") is not None and len(sample["embeddings"]) > 0:
                    dim = len(sample["embeddings"][0])
                    if dim == 768:
                        from langchain_google_genai import GoogleGenerativeAIEmbeddings
                        gemini_key = os.getenv("GEMINI_API_KEY")
                        return GoogleGenerativeAIEmbeddings(
                            model="models/gemini-embedding-001",
                            google_api_key=gemini_key
                        )
                    elif dim == 384:
                        return OnnxChromaEmbedder()
        except Exception:
            pass

    # Fallback to local embeddings
    return OnnxChromaEmbedder()


def combine_context(docs: list) -> str:
    """Join retrieved document chunks into a single context string."""
    formatted_chunks = []
    for i, doc in enumerate(docs, start=1):
        source = doc.metadata.get("source", "Document")
        page = doc.metadata.get("page", None)
        page_info = f" (Page {page + 1})" if page is not None else ""
        source_label = f"[{i}] Source: {os.path.basename(source)}{page_info}"
        formatted_chunks.append(f"{source_label}\n{doc.page_content.strip()}")
    return "\n\n---\n\n".join(formatted_chunks)


def create_rag_chain(db_dir: str = "db", k: int = 3):
    """
    Load Chroma database and build the LangChain LCEL RAG chain.

    Returns:
        tuple: (rag_chain, retriever, vector_store)
    """
    if not os.path.exists(db_dir):
        print(f"Error: Vector database directory '{db_dir}' does not exist.")
        print("Please run 'python ingest.py' first to build the Chroma database.")
        sys.exit(1)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Error: GEMINI_API_KEY environment variable is not set.")
        print("Please provide it in your .env file or environment.")
        sys.exit(1)

    # 1. Load Chroma DB with matching embeddings
    embeddings = get_compatible_embeddings(db_dir)
    vector_store = Chroma(
        persist_directory=db_dir,
        embedding_function=embeddings,
        collection_name="langchain"
    )

    doc_count = vector_store._collection.count() if hasattr(vector_store, "_collection") else 0
    if doc_count == 0:
        print(f"Error: Database at '{db_dir}' contains 0 chunks.")
        print("Please run 'python ingest.py' to ingest document chunks first.")
        sys.exit(1)

    # 2. Create retriever fetching top-k most relevant chunks
    retriever = vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": k}
    )

    # 3. Setup Prompt Template with conversation memory support
    prompt_template = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are a helpful and knowledgeable assistant. "
            "Use the following retrieved context chunks and conversation history to answer the user's question accurately.\n"
            "If the information is not present in the context, acknowledge that the document does not contain enough information to answer.\n"
            "Keep your answer clear, factual, and well-structured.\n\n"
            "Context:\n{context}"
        ),
        MessagesPlaceholder(variable_name="chat_history", optional=True),
        ("human", "{question}"),
    ])

    # 4. Setup Chat Model (uses GEMINI_MODEL env var or defaults to gemini-2.5-flash)
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    chat_model = ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        temperature=0.2,
    )

    # Helper extractors to support both string input and dict with chat_history
    def get_question(x):
        return x["question"] if isinstance(x, dict) else str(x)

    def get_history(x):
        return x.get("chat_history", []) if isinstance(x, dict) else []

    # 5. Build LCEL Chain:
    rag_chain = (
        {
            "context": RunnableLambda(get_question) | retriever | format_docs,
            "question": RunnableLambda(get_question),
            "chat_history": RunnableLambda(get_history),
        }
        | prompt_template
        | chat_model
        | StrOutputParser()
    )

    return rag_chain, retriever, vector_store


def build_conversational_rag(store_path: str = "db", top_k: int = 3, memory_map: dict = None):
    """Build a RAG pipeline with per-session conversation memory.

    Returns:
        (pipeline_with_memory, retriever, vector_store, memory_map)
    """
    if memory_map is None:
        memory_map = {}

    rag_chain, retriever, vector_store = create_rag_chain(db_dir=store_path, k=top_k)

    def fetch_history(session_id: str):
        if session_id not in memory_map:
            memory_map[session_id] = InMemoryChatMessageHistory()
        return memory_map[session_id]

    pipeline_with_memory = RunnableWithMessageHistory(
        rag_chain,
        fetch_history,
        input_messages_key="question",
        history_messages_key="chat_history",
    )

    return pipeline_with_memory, retriever, vector_store, memory_map


def run_query(question: str, rag_chain, retriever, show_chunks: bool = True):
    """Run a single question through the LCEL chain and print the answer."""
    question = question.strip()
    if not question:
        return

    print("\n" + "=" * 60)
    print(f"Question: {question}")
    print("=" * 60)

    # Retrieve and display top chunks if requested
    if show_chunks:
        try:
            chunks = retriever.invoke(question)
            print(f"\n[Retrieved {len(chunks)} relevant chunks from Chroma DB]:")
            for i, chunk in enumerate(chunks, start=1):
                page = chunk.metadata.get("page", None)
                page_str = f" | Page {page + 1}" if page is not None else ""
                source = os.path.basename(chunk.metadata.get("source", "PDF"))
                preview = chunk.page_content.replace("\n", " ").strip()
                if len(preview) > 110:
                    preview = preview[:107] + "..."
                print(f"  [{i}] ({source}{page_str}): \"{preview}\"")
        except Exception as e:
            print(f"(Could not display chunks preview: {e})")

    print("\nGenerating answer with chat model...")
    try:
        answer = rag_chain.invoke(question)
        print("\nAnswer:\n" + answer)
    except Exception as err:
        print(f"\nError generating answer: {err}")

    print("\n" + "-" * 60)


def interactive_terminal(rag_chain, retriever, show_chunks: bool = True):
    """Run an interactive prompt loop in the terminal."""
    print("\n" + "=" * 60)
    print("           Interactive RAG Question-Answering")
    print("=" * 60)
    print("Type your question below and press Enter.")
    print("Type 'exit', 'quit', or 'q' to end the session.\n")

    while True:
        try:
            question = input("\nAsk a question > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting session. Goodbye!")
            break

        if not question:
            continue

        if question.lower() in ("exit", "quit", "q"):
            print("Exiting session. Goodbye!")
            break

        run_query(question, rag_chain, retriever, show_chunks=show_chunks)


def cli_entry():
    parser = argparse.ArgumentParser(
        description="Query the local Chroma vector database using a LangChain LCEL RAG chain."
    )
    parser.add_argument(
        "question",
        nargs="*",
        help="Optional question to ask directly from terminal (e.g., python ask.py 'What is a binary tree?')"
    )
    parser.add_argument(
        "--db-dir",
        default="db",
        help="Path to the Chroma database directory (default: 'db')"
    )
    parser.add_argument(
        "--hide-chunks",
        action="store_true",
        help="Hide the preview of retrieved chunks"
    )

    args = parser.parse_args()

    rag_chain, retriever, vector_store = create_rag_chain(db_dir=args.db_dir, k=3)
    show_chunks = not args.hide_chunks

    if args.question:
        # One-off question passed as CLI arguments
        full_question = " ".join(args.question)
        run_query(full_question, rag_chain, retriever, show_chunks=show_chunks)
    else:
        # Interactive mode where user types questions in terminal
        interactive_terminal(rag_chain, retriever, show_chunks=show_chunks)


if __name__ == "__main__":
    cli_entry()
