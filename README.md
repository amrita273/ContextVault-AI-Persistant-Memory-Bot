# ContextVault-AI-Persistant-Memory-Bot
Persistent-memory AI chatbot built with Python, SQLite, Pydantic structured outputs, NVIDIA NIM, and Streamlit. Automatically extracts, updates, and deletes durable user facts across sessions while keeping chat replies fast.
# ContextVault

**A persistent-memory AI chatbot built with Python, SQLite, Pydantic, NVIDIA NIM, and Streamlit.**

ContextVault automatically extracts, updates, and removes durable user facts across sessions—so your assistant actually remembers you after a restart without bloating every prompt with old chat logs.

## Why ContextVault?

Most script-based chatbots are stateless: close the window and everything vanishes. ContextVault separates **short-term conversation** from **long-term memory**, storing key facts (goals, skills, preferences) in SQLite and keeping them up to date automatically.

```text
You: I live in Agartala.      -> saved to memory.db
You: I have moved to Delhi.   -> previous fact replaced

# restart the app

You: Where do I live?         -> Delhi
```

## Features

| Feature | What it does |
| --- | --- |
| **Persistent memory** | Stores durable facts in `memory.db` and reloads them across restarts. |
| **Atomic updates** | Replaces outdated facts inside a single SQLite transaction (all or nothing). |
| **Structured extraction** | Validates every memory change with a Pydantic schema (`add`, `delete_ids`). |
| **Two interfaces** | Run it from the terminal (`main.py`) or in a Streamlit web app (`app.py`). |
| **Memory dashboard** | Inspect or delete saved facts, clear chat/DB, and track timings and update counts. |
| **Fast replies** | Streams/returns the answer first, then extracts memory updates afterward. |
| **Short-term context** | Keeps the last 5 exchanges (10 messages) for smooth follow-up questions. |
| **Optional thinking mode** | Model reasoning toggle is available and off by default. |

## How It Works

Each turn runs a simple six-step pipeline:

1. Receive the user's message.
2. Load saved facts from SQLite along with the last 10 messages.
3. Generate a response via NVIDIA NIM.
4. Display the reply to the user right away.
5. Extract memory updates as validated Pydantic JSON (`add` / `delete_ids`).
6. Commit the changes to `memory.db` in a single atomic transaction.

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Language** | Python 3.12 |
| **LLM Endpoint** | NVIDIA NIM (via the `openai` SDK) |
| **Default Model** | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| **Validation** | Pydantic |
| **Database** | SQLite (`sqlite3`) |
| **Web UI** | Streamlit |
| **Config** | `python-dotenv` |

## Quick Start

### 1. Clone the repository

```bash
git clone [https://github.com/amrita273/contextvault.git](https://github.com/amrita273/contextvault.git)
cd contextvault
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
```

- **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure your API key

Copy the example environment file:

- **Windows:** `copy .env.example .env`
- **macOS / Linux:** `cp .env.example .env`

Generate a free API key on **NVIDIA Build** and add it to `.env`:

```env
NVIDIA_API_KEY=nvapi-your_key_here
NVIDIA_MODEL=nvidia/nemotron-3.5-lightning-30b-a3b
```

### 5. Run the app

```bash
# Web UI (Streamlit)
python -m streamlit run app.py

# Terminal CLI
python main.py
```

#### Terminal Commands

| Command | Action |
| --- | --- |
| `/memories` | List all saved facts |
| `/clear` | Wipe the database and chat history |
| `exit` / `quit` | Close the app |

## Project Structure

```text
contextvault/
├── main.py          # CLI chatbot, SQLite helpers, memory reconciliation
├── app.py           # Streamlit web UI
├── requirements.txt # Python dependencies
├── .env.example     # Environment variable template
├── .gitignore       # Excludes .env, memory.db, cache, and venv
├── assets/
│   └── demo.png     # Interface screenshot
└── README.md
```

## Design Decisions

- **Reply first, remember second:** Showing the assistant's reply before running extraction keeps perceived latency close to a single API call.
- **Thinking off for extraction:** Passing `enable_thinking: False` keeps memory updates fast and reduces malformed JSON errors.

## Known Limitations

- **Prompt-based secret filtering:** Sensitive data filtering relies on prompting and can miss edge cases—avoid entering secrets or private credentials.
- **Exact-match deduplication:** The database only blocks exact duplicate strings; catching paraphrased duplicates depends on the model.
- **Prototype-grade endpoints:** NVIDIA NIM's free endpoints are intended for prototyping, not production workloads.

## Roadmap

- [ ] Regex filter to block secrets before database writes
- [ ] Embedding-based duplicate detection
- [ ] Fallback provider (Groq or Gemini) for `429` / `503` errors
