from contextlib import closing
import os
import time

from openai import OpenAI
import streamlit as st

from main import (
    HISTORY_LIMIT,
    MODEL,
    NVIDIA_BASE_URL,
    get_memories,
    init_db,
    reconcile_memories,
)

DB_PATH = "memory.db"

st.set_page_config(page_title="ContextVault", page_icon="🧠", layout="wide")


def get_client() -> OpenAI | None:
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        return None
    return OpenAI(base_url=NVIDIA_BASE_URL, api_key=api_key)


def delete_memory(mid: int) -> None:
    with closing(init_db(DB_PATH)) as conn:
        with conn:
            conn.execute("DELETE FROM memories WHERE id = ?", (mid,))


def clear_all_memories() -> None:
    with closing(init_db(DB_PATH)) as conn:
        with conn:
            conn.execute("DELETE FROM memories")


# --- Verify API key ---
client = get_client()
if not client:
    st.error("NVIDIA_API_KEY not found. Add it to your .env file and refresh the page.")
    st.stop()

# --- Store chat messages for the current browser session ---
if "messages" not in st.session_state:
    st.session_state.messages = []

# --- Load current saved memories from SQLite ---
with closing(init_db(DB_PATH)) as conn:
    memories = get_memories(conn)

# --- Sidebar: settings + live memory panel ---
with st.sidebar:
    st.title("ContextVault")
    st.caption(f"Model: `{MODEL}`")
    st.metric("Saved memories", len(memories))

    enable_thinking = st.toggle(
        "Enable thinking for chat",
        value=False,
        help="Off is faster for everyday chat. Memory extraction stays fast either way.",
    )
    show_details = st.toggle("Show timing & memory changes", value=True)

    st.divider()
    st.subheader("Stored Memories")
    if not memories:
        st.info("No saved facts yet. Share a goal, skill, or preference in chat.")
    else:
        for mid, fact in memories:
            col_fact, col_del = st.columns([5, 1])
            col_fact.markdown(f"**[{mid}]** {fact}")
            if col_del.button("✕", key=f"del_{mid}", help="Delete this memory"):
                delete_memory(mid)
                st.toast(f"Deleted memory [{mid}]")
                st.rerun()

    st.divider()
    if st.button("Clear chat view", width="stretch"):
        st.session_state.messages = []
        st.rerun()

    if st.button("Clear all memories & chat", type="primary", width="stretch"):
        clear_all_memories()
        st.session_state.messages = []
        st.toast("Cleared all stored memories.")
        st.rerun()

# --- Main chat area ---
st.header("ContextVault Chatbot")
st.caption(
    f"Keeps your last {HISTORY_LIMIT // 2} exchanges in context and stores durable facts in `memory.db`."
)

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if show_details and msg.get("meta"):
            st.caption(msg["meta"])
        if msg.get("mem_warning"):
            st.warning(msg["mem_warning"])

prompt = st.chat_input("Ask a question or tell me something about yourself...")

if prompt:
    # 1. Show the user's message immediately
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 2. Build system prompt from saved SQLite facts + recent chat window
    memory_block = "\n".join(f"- {fact}" for _, fact in memories) or "No saved facts yet."
    system_prompt = (
        "You are ContextVault, a helpful AI assistant with persistent memory. "
        "Use the user context below naturally, without mentioning stored notes.\n\n"
        f"Remembered User Context:\n{memory_block}"
    )
    prior_history = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages[:-1][-HISTORY_LIMIT:]
    ]
    api_messages = (
        [{"role": "system", "content": system_prompt}]
        + prior_history
        + [{"role": "user", "content": prompt}]
    )

    # 3. Generate reply and display it BEFORE running memory extraction
    with st.chat_message("assistant"):
        reply = ""
        meta_parts: list[str] = []
        mem_warning = ""
        reply_slot = st.empty()

        with st.status("Generating reply...", expanded=False) as status:
            t0 = time.perf_counter()
            try:
                response = client.chat.completions.create(
                    model=MODEL,
                    messages=api_messages,
                    extra_body={"chat_template_kwargs": {"enable_thinking": enable_thinking}},
                    stream=False,
                )
                chat_secs = time.perf_counter() - t0
                reply = (response.choices[0].message.content or "").strip()
                if not reply:
                    reply = "(No reply received. Please try rephrasing.)"
                meta_parts.append(f"Chat: {chat_secs:.2f}s")
                reply_slot.markdown(reply)
            except Exception as error:
                st.session_state.messages.pop()  # don't leave an unanswered prompt in history
                status.update(label="Chat request failed", state="error", expanded=True)
                st.error(f"Request failed: {error}")
                st.stop()

            # 4. Update SQLite memories right after displaying the reply
            status.update(label="Checking memory updates...", state="running")
            t1 = time.perf_counter()
            try:
                with closing(init_db(DB_PATH)) as conn:
                    before_map = dict(memories)
                    reconcile_memories(client, conn, prompt, memories)
                    after_map = dict(get_memories(conn))

                mem_secs = time.perf_counter() - t1
                added = [v for k, v in after_map.items() if k not in before_map]
                removed = [v for k, v in before_map.items() if k not in after_map]

                meta_parts.append(f"Memory: {mem_secs:.2f}s")
                if added:
                    meta_parts.append(f"+{len(added)} saved")
                if removed:
                    meta_parts.append(f"-{len(removed)} removed")
                if not added and not removed:
                    meta_parts.append("no memory change")
                status.update(label=" | ".join(meta_parts), state="complete", expanded=False)
            except Exception as error:
                mem_secs = time.perf_counter() - t1
                meta_parts.append(f"Memory failed ({mem_secs:.2f}s)")
                mem_warning = f"Memory not updated: {error}"
                status.update(label="Reply sent (memory not updated)", state="error", expanded=True)

    # 5. Save assistant message and refresh so the sidebar stays in sync
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": reply,
            "meta": " · ".join(meta_parts),
            "mem_warning": mem_warning,
        }
    )
    st.rerun()