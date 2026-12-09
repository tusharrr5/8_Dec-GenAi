#!/usr/bin/env python3
"""
FastAPI backend for the RAG + Conversation Memory Chatbot.

Exposes '/ask' (POST/GET), '/health', and serves the static chat UI at '/'.
"""

import os
import sys
import warnings

# Ensure unbuffered standard output for clean logs
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)

os.environ["PYTHONWARNINGS"] = "ignore"
warnings.filterwarnings("ignore")
warnings.simplefilter("ignore")
try:
    from langchain_core._api.deprecation import LangChainDeprecationWarning
    warnings.filterwarnings("ignore", category=LangChainDeprecationWarning)
except ImportError:
    pass

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import uvicorn

from ask import build_conversational_rag

# Load environment variables
load_dotenv()

# Initialize FastAPI application
app = FastAPI(
    title="Gemini RAG Chatbot API & Web UI",
    description="FastAPI service with Gemini/ChatGPT UI wrapping LangChain LCEL RAG chain and Chroma DB.",
    version="1.0.0"
)

# Enable CORS for browser access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],            # Allow requests from any origin/domain
    allow_credentials=True,
    allow_methods=["*"],            # Allow all HTTP methods (GET, POST, OPTIONS, etc.)
    allow_headers=["*"],            # Allow all headers
)

# Mount static assets directory
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Initialize the conversational RAG pipeline from the local Chroma store
print("Initializing RAG + Memory chain from existing vector store 'db'...")
try:
    rag_pipeline, doc_retriever, chroma_store, memory_store = build_conversational_rag(
        store_path="db",
        top_k=3
    )
    print("RAG + Memory chain successfully initialized and ready!")
except Exception as init_err:
    print(f"Error initializing RAG chain: {init_err}")
    rag_pipeline = None


class QueryPayload(BaseModel):
    """Request body for POST /ask."""
    question: str = Field(..., description="The user's question to query the chatbot.")
    session_id: str = Field(default="default", description="Unique conversation session ID for memory tracking.")

    class Config:
        json_schema_extra = {
            "example": {
                "question": "What is a binary search tree?",
                "session_id": "session_1"
            }
        }


class QueryResult(BaseModel):
    """Response payload for /ask."""
    question: str
    answer: str
    session_id: str


@app.get("/")
def serve_frontend():
    """Serve the static chat interface."""
    entry_html = os.path.join(static_dir, "index.html")
    if os.path.exists(entry_html):
        return FileResponse(entry_html)
    return {
        "status": "online",
        "service": "RAG Chatbot API",
        "endpoints": {
            "ask_post": "POST /ask (JSON body: {'question': '...', 'session_id': '...'})",
            "docs": "/docs"
        }
    }


@app.get("/health")
def status_check():
    """Return service readiness status."""
    return {"status": "ok", "chain_ready": rag_pipeline is not None}


@app.post("/ask", response_model=QueryResult)
async def handle_ask_post(body: QueryPayload):
    """Process a user question through the RAG pipeline with session memory."""
    if rag_pipeline is None:
        raise HTTPException(
            status_code=500,
            detail="RAG chain is not initialized. Please ensure the 'db' folder exists and GEMINI_API_KEY is configured."
        )

    trimmed_q = body.question.strip() if body.question else ""
    if not trimmed_q:
        raise HTTPException(status_code=400, detail="The 'question' field cannot be empty.")

    sid = body.session_id.strip() or "default"

    try:
        run_cfg = {"configurable": {"session_id": sid}}
        reply_text = rag_pipeline.invoke({"question": trimmed_q}, config=run_cfg)

        return QueryResult(
            question=trimmed_q,
            answer=str(reply_text),
            session_id=sid
        )
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Failed to generate answer: {str(err)}")


@app.get("/ask", response_model=QueryResult)
async def handle_ask_get(
    question: str = Query(..., description="The user's question"),
    session_id: str = Query(default="default", description="Conversation session ID")
):
    """Convenience GET endpoint for quick browser or curl testing."""
    return await handle_ask_post(QueryPayload(question=question, session_id=session_id))


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    print(f"Starting server on http://localhost:{port}")
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=True)
