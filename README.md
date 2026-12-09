# ⚡ AI Quick Tutor

A lightweight, scalable, and ultra-fast AI Tutor web application built using **Python**, **Streamlit**, and the official **Google Gemini API** (`google-genai` SDK).

Designed as a **fast study assistant**, AI Quick Tutor provides direct, one-line answers or compact JSON cards for quick learning without fluff, jokes, or long explanations.

---

## 🌟 Key Features

- **Ultra-Concise Answers**: Defaults to direct, 1-line answers in plain language.
- **Structured JSON Cards**: Automatically returns clean visual cards for comparisons, multi-step processes, key points, and code fixes.
- **Context-Aware Follow-ups**: Maintains recent conversation turns so you can ask follow-up questions (e.g., "What is its complexity?").
- **Clean Architecture**: Decoupled modules for UI, API service, prompts, response parsing, and configuration.
- **Secure & Production-Ready**: API keys loaded via environment variables (`.env`). Secrets are never hardcoded or exposed.
- **Robust Error Handling**: Gracefully catches missing API keys, rate limits, network failures, and invalid JSON responses.

---

## 📁 Project Folder Structure

```text
ai-tutor/
│
├── app/
│   ├── __init__.py
│   ├── main.py                  # Streamlit UI & Session State
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   └── gemini_service.py    # Google Gemini API Integration & Error Handling
│   │
│   ├── prompts/
│   │   ├── __init__.py
│   │   └── tutor_prompt.py      # System instructions for concise/JSON output
│   │
│   ├── utils/
│   │   ├── __init__.py
│   │   └── response_parser.py   # Distinguishes and validates plain text vs JSON cards
│   │
│   └── config/
│       ├── __init__.py
│       └── settings.py          # Environment configuration loader
│
├── .env                         # Environment variables (ignored by git)
├── .env.example                 # Example template for environment variables
├── .gitignore                   # Git ignore file
├── requirements.txt             # Python dependencies
└── README.md                    # Project documentation
```

---

## 🚀 Quick Start Guide

### Prerequisites

- Python 3.9 or higher
- A Google Gemini API Key (Get one from [Google AI Studio](https://aistudio.google.com/))

---

### Step 1: Clone or Navigate to Directory

```bash
cd ai-tutor
```

---

### Step 2: Set Up Virtual Environment

#### On macOS / Linux:
```bash
python3 -m venv venv
source venv/bin/activate
```

#### On Windows:
```cmd
python -m venv venv
venv\Scripts\activate
```

---

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

---

### Step 4: Configure Gemini API Key

1. Copy `.env.example` to `.env`:

   ```bash
   cp .env.example .env
   ```

2. Open `.env` in a text editor and add your Gemini API Key:

   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ```

---

### Step 5: Run the Streamlit Application

```bash
streamlit run app/main.py
```

The app will open automatically in your web browser at `http://localhost:8501`.

---

### Step 6: Query Knowledge Base with RAG (`ask.py`)

You can query your ingested documents (`sample.pdf` / `db`) using the LangChain LCEL RAG script:

#### Interactive Terminal Mode:
```bash
python ask.py
```
This starts an interactive prompt where you can type questions directly in the terminal:
```text
Ask a question > What is a binary tree?
```

#### One-Shot Question:
```bash
python ask.py "What is a binary tree?"
```

#### Ingest New Documents (`ingest.py`):
```bash
python ingest.py path/to/document.pdf
```

---

### Step 7: Run the FastAPI Server (`server.py`)

Run the FastAPI backend with CORS enabled:

```bash
python server.py
# or: uvicorn server:app --reload --port 8000
```

The API will be accessible at:
- **Interactive API Docs**: `http://localhost:8000/docs`
- **POST `/ask` Endpoint**:
  ```bash
  curl -X POST "http://localhost:8000/ask" \
       -H "Content-Type: application/json" \
       -d '{"question": "What is BST?", "session_id": "user_1"}'
  ```

---

## 💡 Example Questions

| Question Type | User Input Example | Expected Output Style |
|---|---|---|
| **Simple Definition** | `"What is recursion?"` | `"Recursion is a technique where a function calls itself to solve smaller versions of the same problem."` |
| **Comparison** | `"Array vs Linked List"` | **JSON Card**: O(1) random access vs O(n) traversal. |
| **Multi-step Process** | `"Steps to compile C code"` | **JSON Card**: Preprocessing ➔ Compilation ➔ Assembly ➔ Linking. |
| **Follow-up** | `"What is binary search?"` <br> Follow-up: `"What is its time complexity?"` | Tutor resolves "its" to Binary Search and answers: `"Binary search time complexity is O(log n)."`. |

---

## 🛠️ Troubleshooting

- **Missing API Key Error**: Ensure `.env` exists in the root folder and contains `GEMINI_API_KEY=...`.
- **Invalid API Key Error**: Verify that your API key is active and correctly copied from Google AI Studio.
- **ModuleNotFoundError**: Ensure your virtual environment is active (`source venv/bin/activate`) before running Streamlit.

---

## 🔒 Security Best Practices

- `.env` is listed in `.gitignore` to prevent committing secrets to version control.
- Never display or log the `GEMINI_API_KEY` in Streamlit UI components or application logs.
# 8_Dec-GenAi
