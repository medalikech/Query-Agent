"""
QueryAgent - Streamlit chat UI
Run with: streamlit run app.py
"""
import pandas as pd
import streamlit as st

from src.agent import QueryAgent

st.set_page_config(page_title="QueryAgent", page_icon="🧠", layout="wide")

st.title("🧠 QueryAgent")
st.caption("Ask your database a question in plain language — get SQL and answers instantly.")


@st.cache_resource
def load_agent():
    return QueryAgent()


def show_download_button(df: pd.DataFrame, key: str):
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download CSV",
        data=csv_bytes,
        file_name="queryagent_results.csv",
        mime="text/csv",
        key=key,
    )


try:
    agent = load_agent()
except Exception as e:
    st.error(
        "Couldn't connect to the database or the local LLM. "
        "Check your .env settings and make sure MySQL and Ollama are running.\n\n"
        f"Details: {e}"
    )
    st.stop()

if "history" not in st.session_state:
    st.session_state.history = []

# Render past conversation
for i, entry in enumerate(st.session_state.history):
    with st.chat_message("user"):
        st.write(entry["question"])
    with st.chat_message("assistant"):
        if entry["result"].error:
            st.error(entry["result"].error)
        else:
            st.code(entry["result"].sql, language="sql")
            if entry["result"].rows:
                df = pd.DataFrame(entry["result"].rows, columns=entry["result"].columns)
                st.dataframe(df, use_container_width=True)
                show_download_button(df, key=f"download_history_{i}")
            if entry.get("summary"):
                st.write(entry["summary"])

# Chat input
question = st.chat_input("Ask a question about your data...")
if question:
    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = agent.ask(question)
            summary = None
            if not result.error:
                st.code(result.sql, language="sql")
                if result.rows:
                    df = pd.DataFrame(result.rows, columns=result.columns)
                    st.dataframe(df, use_container_width=True)
                    show_download_button(df, key=f"download_new_{len(st.session_state.history)}")
                    summary = agent.summarize(result)
                    st.write(summary)
                else:
                    st.info("Query ran successfully but returned no rows.")
            else:
                st.error(result.error)

    st.session_state.history.append({"question": question, "result": result, "summary": summary})

with st.sidebar:
    st.subheader("Settings")
    st.write("Edit `.env` to change DB or model settings, then restart the app.")
    if st.button("Clear conversation"):
        st.session_state.history = []
        st.rerun()