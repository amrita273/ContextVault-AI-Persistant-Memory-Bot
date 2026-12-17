import os
import sqlite3

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

load_dotenv()
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
MODEL = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
HISTORY_LIMIT = 10  # messages kept for follow-up questions (5 exchanges)


class MemoryUpdate(BaseModel):
    add: list[str]
    delete_ids: list[int]


def init_db(db_path: str = "memory.db") -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fact TEXT UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn


def get_memories(conn: sqlite3.Connection) -> list[tuple[int, str]]:
    return conn.execute("SELECT id, fact FROM memories ORDER BY id").fetchall()


def reconcile_memories(
    client: OpenAI, conn: sqlite3.Connection, user_msg: str, existing: list[tuple[int, str]]
) -> None:
    """Add new user facts and remove outdated ones."""
    existing_block = "\n".join(f"[{mid}] {fact}" for mid, fact in existing) or "None"
    prompt = (
        "You manage long-term user memory for an AI assistant.\n"
        "1. Put new durable facts, preferences, skills or goals in `add`.\n"
        "2. If the message changes a saved fact, put its ID in `delete_ids` "
        "and the new fact in `add`.\n"
        "3. Return empty lists for greetings and general questions.\n"
        "4. Never save passwords, API keys or ID numbers.\n\n"
        f"Existing Memories:\n{existing_block}\n\n"
        f"Latest User Message:\n{user_msg}"
    )
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "MemoryUpdate",
                "schema": MemoryUpdate.model_json_schema(),
            },
        },
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        stream=False,
    )
    raw = (response.choices[0].message.content or "").strip()
    if not raw:
        return
    update = MemoryUpdate.model_validate_json(raw)

    valid_ids = {mid for mid, _ in existing}
    with conn:  # all changes succeed together, or none do
        for mid in update.delete_ids:
            if mid in valid_ids:
                conn.execute("DELETE FROM memories WHERE id = ?", (mid,))
        for fact in update.add:
            if fact.strip():
                conn.execute("INSERT OR IGNORE INTO memories (fact) VALUES (?)", (fact.strip(),))


def chat(client: OpenAI, conn: sqlite3.Connection, user_msg: str, history: list[dict]) -> str:
    memories = get_memories(conn)
    memory_block = "\n".join(f"- {fact}" for _, fact in memories) or "No saved facts yet."
    system_prompt = (
        "You are ContextVault, a helpful AI assistant with persistent memory. "
        "Use the user context below naturally, without mentioning stored notes.\n\n"
        f"Remembered User Context:\n{memory_block}"
    )
    message = {"role": "user", "content": user_msg}
    messages = [{"role": "system", "content": system_prompt}] + history + [message]

    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        stream=False,
    )
    reply = (response.choices[0].message.content or "").strip()
    if not reply:
        reply = "(No reply received. Please try rephrasing.)"
    print(f"\nAssistant: {reply}\n", flush=True)

    history.extend([message, {"role": "assistant", "content": reply}])
    del history[:-HISTORY_LIMIT]

    try:
        reconcile_memories(client, conn, user_msg, memories)
    except Exception as error:  # a memory failure must not lose the reply
        print(f"(Memory not updated: {error})")
    return reply


def main() -> None:
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        print("Add NVIDIA_API_KEY to your .env file first.")
        return

    client = OpenAI(base_url=NVIDIA_BASE_URL, api_key=api_key)
    conn = init_db()
    history: list[dict] = []
    print(f"ContextVault ready! (Model: {MODEL}) Commands: '/memories' | '/clear' | 'exit'\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in {"exit", "quit"}:
            break
        if cmd == "/memories":
            rows = get_memories(conn)
            print("\n".join(f"[{mid}] {fact}" for mid, fact in rows) or "(empty)")
            continue
        if cmd == "/clear":
            with conn:
                conn.execute("DELETE FROM memories")
            history.clear()
            print("Cleared all stored memories.")
            continue

        try:
            chat(client, conn, user_input, history)
        except Exception as error:
            print(f"Request failed: {error}. Please try again.")

    conn.close()
    print("Goodbye!")


if __name__ == "__main__":
    main()