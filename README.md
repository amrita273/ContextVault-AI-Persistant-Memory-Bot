# ContextVault-AI-Persistant-Memory-Bot
Persistent-memory AI chatbot built with Python, SQLite, Pydantic structured outputs, NVIDIA NIM, and Streamlit. Automatically extracts, updates, and deletes durable user facts across sessions while keeping chat replies fast.
<div align="center">
💡 Why ContextVault?

Close a typical script-based chatbot and it forgets everything. ContextVault keeps the durable facts (goals, skills, preferences) in SQLite, so they survive restarts without sending your entire chat log with every prompt.

Illustrative example

text
You: I live in Agartala.                →  saved
You: I have moved to Delhi.             →  old fact replaced
(restart the app)
You: Where do I live?                   →  Delhi

✨ Features
Feature	What you get
💾 Persistent memory	Facts are saved in memory.db and reloaded after restarts
🔄 Atomic updates	Outdated facts are replaced inside one transaction: all or nothing
🧩 Structured output	A Pydantic schema (add, delete_ids) validates memory changes
🖥️ Two interfaces	Terminal (main.py) or Streamlit web app (app.py)
📊 Memory dashboard	View or delete facts, clear chat or database, check timings and update counts
⚡ Responsive replies	The answer appears before memory extraction runs
🪟 Short-term context	Keeps the last 5 exchanges for follow-up questions
🧠 Thinking toggle	Model thinking mode is optional and off by default

⚙️ How It Works
User message
Load facts from SQLite + last 10 messages
NVIDIA NIM generates reply
Reply shown to user
Extract memory changes as Pydantic JSON
Update memory.db in one transaction

🛠️ Tech Stack
Layer	Technology
Language	Python 3.12
LLM endpoint	NVIDIA NIM, through the openai SDK
Default model	nvidia/nemotron-3.5-lightning-30b-a3b
Validation	Pydantic
Database	SQLite (sqlite3)
Web UI	Streamlit
Configuration	python-dotenv
🚀 Quick Start

1. Clone the repository

bash
git clone https://github.com/amrita273/contextvault.git
cd contextvault

2. Create and activate a virtual environment

bash
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

3. Install dependencies

bash
pip install -r requirements.txt

4. Add your API key

bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env

Create a free key at NVIDIA Build, then add it to .env:

env
NVIDIA_API_KEY=nvapi-your_key_here
NVIDIA_MODEL=nvidia/nemotron-3.5-lightning-30b-a3b

5. Run

bash
python -m streamlit run app.py   # Web UI
python main.py                   # Terminal
Terminal command	Action
/memories	List saved facts
/clear	Wipe database and history
exit / quit	Close the app

📁 Project Structure
text
contextvault/
├── main.py            # CLI chatbot, SQLite helpers, memory reconciliation
├── app.py             # Streamlit web UI
├── requirements.txt   # Dependencies
├── .env.example       # Environment variable template
├── .gitignore         # Excludes .env, memory.db, cache, venv
├── assets/
│   └── demo.png       # Interface screenshot
└── README.md
🔍 Design Decisions
Reply first, remember second: perceived response time stays close to a single API call.
Thinking off for extraction: enable_thinking: False keeps it fast and helps prevent malformed JSON.

⚠️ Limitations
Secret filtering relies on the prompt, so it can miss edge cases. Don't enter sensitive data.
Only exact duplicates are blocked by the database. Paraphrased ones depend on the model.
NVIDIA NIM's free endpoints are meant for prototyping, not production.

[ ] Regex filter to block secrets before database writes
[ ] Embedding-based duplicate detection
[ ] Fallback provider (Groq or Gemini) on 429 / 503 errors
