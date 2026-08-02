# QueryAgent 🧠🗄️

**QueryAgent** is an intelligent agent that bridges the gap between your questions and your data.
It translates natural language into precise, optimized SQL queries — instantly. By analyzing the
structure of your MySQL database, it lets anyone extract strategic insights without needing to
know SQL, turning your database into a responsive, always-available (24/7) analytics assistant.

This build uses:
- **Python** + **LangChain** for the agent logic
- **MySQL** as the target database
- A **local, open-source LLM** (via [Ollama](https://ollama.com)) — no API keys, no data leaving your machine
- **Streamlit** for a simple chat-like web UI

---

## 1. How it works (architecture)

```
┌─────────────┐     natural language      ┌──────────────────┐
│   User      │ ─────────────────────────▶│   Streamlit UI    │
│ (browser)   │                            │     (app.py)      │
└─────────────┘                            └─────────┬─────────┘
                                                       │
                                                       ▼
                                          ┌────────────────────────┐
                                          │      QueryAgent          │
                                          │      (src/agent.py)      │
                                          │  LangChain SQL chain      │
                                          └───────┬──────────┬──────┘
                                                   │          │
                                    reads schema   │          │  local inference
                                                   ▼          ▼
                                     ┌───────────────┐  ┌──────────────┐
                                     │   MySQL DB     │  │  Ollama LLM   │
                                     │  (src/db.py)   │  │ (llama3.1 /   │
                                     │                │  │  sqlcoder)     │
                                     └───────────────┘  └──────────────┘
```

**Flow:**
1. The user types a question in plain language (e.g. *"What were our top 5 customers by revenue last month?"*).
2. `db.py` introspects the MySQL schema (tables, columns, relationships) and hands it to the agent as context.
3. `agent.py` sends the question + schema to the local LLM through LangChain, which generates a SQL query.
4. The query is validated and executed against MySQL.
5. Results are returned to the UI as a table, along with the generated SQL (for transparency/auditing)
   and, optionally, a short natural-language summary of the results.

---

## 2. Tech stack

| Layer          | Choice                                   | Why |
|-----------------|-------------------------------------------|-----|
| Language        | Python 3.10+                              | Best ecosystem for LangChain / data tooling |
| Orchestration   | LangChain                                 | Ready-made SQL agent/chain abstractions |
| LLM             | Local model via Ollama (e.g. `llama3.1`, or `sqlcoder` for SQL-specialized generation) | No API cost, full data privacy, works offline |
| Database        | MySQL                                     | Your existing data store |
| DB driver       | SQLAlchemy + PyMySQL                      | Standard, reliable, LangChain-compatible |
| UI              | Streamlit                                 | Fast to build a chat-style interface in pure Python |

---

## 3. Prerequisites

Before you start, install:

1. **Python 3.10+** — [python.org](https://www.python.org/downloads/)
2. **MySQL Server** (local or remote) with a database you want to query
3. **Ollama** — [ollama.com/download](https://ollama.com/download)
   Once installed, pull a model:
   ```bash
   ollama pull llama3.1        # general-purpose, solid at SQL
   # or, for SQL-specialized generation:
   ollama pull sqlcoder
   ```

---

## 4. Project structure

```
queryagent/
├── README.md              ← this file
├── requirements.txt        ← Python dependencies
├── .env.example             ← template for your config/secrets
├── app.py                   ← Streamlit chat UI (entry point)
├── src/
│   ├── __init__.py
│   ├── config.py            ← loads settings from .env
│   ├── db.py                ← MySQL connection + schema introspection
│   └── agent.py              ← LangChain SQL agent (question → SQL → results)
└── docs/
    ├── ARCHITECTURE.md       ← deeper technical notes
    └── SETUP_GUIDE.md         ← step-by-step setup & troubleshooting
```

---

## 5. Installation

```bash
# 1. Clone / unzip the project, then enter the folder
cd queryagent

# 2. Create a virtual environment
python -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy the env template and fill in your DB credentials
cp .env.example .env
```

Edit `.env`:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=your_database

OLLAMA_MODEL=llama3.1
OLLAMA_BASE_URL=http://localhost:11434
```

Make sure Ollama is running in the background (it usually starts automatically after install,
or run `ollama serve`).

---

## 6. Running QueryAgent

```bash
streamlit run app.py
```

This opens a browser tab with a chat interface. Type a question like:

> "How many orders were placed in the last 30 days?"

QueryAgent will:
- Show the SQL it generated
- Show the query results as a table
- Optionally summarize the answer in plain language

---

## 7. Extending the project (roadmap ideas)

Once the basic version works, natural next steps:

- **Query validation / safety layer**: block `DROP`, `DELETE`, `UPDATE` etc. — make the agent read-only by default (important for production use).
- **Result caching**: avoid re-querying the LLM for repeated questions.
- **Multi-turn memory**: let users ask follow-up questions ("now break that down by region").
- **Scheduled reports**: run saved questions on a cron schedule and email/Slack the results (matches the "24/7 automated reports" pitch in your reference project).
- **Support for more databases**: PostgreSQL, SQL Server, SQLite — SQLAlchemy makes this mostly a config change.
- **Switch to a hosted LLM**: if local models aren't accurate enough, swap `agent.py`'s LLM provider for Claude or OpenAI — LangChain makes this a one-line change.
- **Authentication**: add login so QueryAgent can be safely used by a whole team.
- **Query explainability**: highlight which tables/columns were used and why.

---

## 8. Troubleshooting

See `docs/SETUP_GUIDE.md` for detailed troubleshooting steps (connection errors, model too slow/inaccurate, schema not detected, etc.).
