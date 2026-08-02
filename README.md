# QueryAgent 🧠🗄️

**QueryAgent** is an intelligent agent that bridges the gap between your questions and your data.
It translates natural language into precise, optimized SQL queries — instantly. By analyzing the
structure of your MySQL database, it lets anyone extract strategic insights without needing to
know SQL, turning your database into a responsive, always-available (24/7) analytics assistant.

This build uses:
- **Python** + **LangChain** for the agent logic
- **MySQL** as the target database
- A **local, open-source LLM** (via [Ollama](https://ollama.com)) — no API keys, no data leaving your machine
- **Streamlit** for a chat-like web UI, with CSV export on every result
- **JSONL query logging** for auditing every question/SQL/outcome

> **Status:** this version has been built, debugged, and tested end-to-end on Windows against a
> live MySQL database. Every fix below reflects a real issue hit and resolved during setup —
> keep this doc updated as you make further changes.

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
                                     │  (src/db.py)   │  │  (llama3.1)    │
                                     └───────────────┘  └──────────────┘
                                                   │
                                                   ▼
                                     ┌──────────────────────────┐
                                     │  logs/query_log.jsonl      │
                                     │  (src/query_logger.py)      │
                                     └──────────────────────────┘
```

**Flow:**
1. The user types a question in plain language (e.g. *"What is the average order amount for customers in France?"*).
2. `db.py` introspects the MySQL schema (tables, columns, sample rows) and hands it to the agent as context.
3. `agent.py` sends the question + schema to the local LLM through LangChain (`create_sql_query_chain`), which generates raw SQL text.
4. `_clean_sql()` extracts just the SQL statement from the model's raw output — chat models
   frequently prepend commentary like `Question: ...` before the actual query, so this step
   locates the first real SQL keyword and trims everything before it.
5. The query is checked against a basic read-only safety filter, then executed directly via a
   SQLAlchemy engine connection (not LangChain's `db.run()` — see §4 below for why).
6. Every interaction — success, safety block, or error — is logged to `logs/query_log.jsonl`.
7. Results are shown in the UI as a table with a **Download CSV** button, plus an optional
   plain-language summary of the answer.

---

## 2. Tech stack

| Layer          | Choice                                   | Why |
|-----------------|-------------------------------------------|-----|
| Language        | Python 3.10+                              | Best ecosystem for LangChain / data tooling |
| Orchestration   | LangChain 1.x + `langchain-classic`       | `create_sql_query_chain` moved to `langchain_classic` in LangChain 1.0 |
| LLM             | Local model via Ollama (`llama3.1`)       | No API cost, full data privacy, works offline |
| Database        | MySQL                                     | Your existing data store |
| DB driver       | SQLAlchemy + PyMySQL                      | Direct query execution with reliable structured results |
| UI              | Streamlit                                 | Chat-style interface in pure Python |
| Logging         | Plain JSONL file                          | Zero-dependency, greppable, loadable into pandas |

---

## 3. Project structure

```
queryagent/
├── README.md                  ← this file
├── requirements.txt            ← Python dependencies
├── .env.example                 ← template for your config/secrets
├── app.py                       ← Streamlit chat UI (entry point)
├── src/
│   ├── __init__.py
│   ├── config.py                ← loads settings from .env (URL-encodes DB credentials)
│   ├── db.py                    ← MySQL connection, schema introspection, SQLAlchemy engine
│   ├── agent.py                  ← LangChain SQL agent (question → SQL → results), with logging
│   └── query_logger.py            ← writes every interaction to logs/query_log.jsonl
├── logs/
│   └── query_log.jsonl           ← created automatically on first query
└── docs/
    ├── ARCHITECTURE.md            ← deeper technical notes
    └── SETUP_GUIDE.md              ← step-by-step setup & troubleshooting
```

---

## 4. Fixes applied during setup (read this if you hit similar errors)

These are real issues hit while getting this project running — documented so future changes
don't reintroduce them:

| Symptom | Cause | Fix |
|---|---|---|
| `ImportError: cannot import name 'create_sql_query_chain'` | LangChain 1.0+ moved this out of the main `langchain` package | Install `langchain-classic`, import from `langchain_classic.chains` |
| `Can't connect to MySQL server on '120@localhost'` | Password containing `@` broke the connection URL, since `@` is a URL separator | `config.db_uri` now URL-encodes user/password with `urllib.parse.quote_plus` |
| `Unknown database 'your_database'` | `.env` still had the placeholder value | Set `DB_NAME` to your real database name |
| SQL syntax error near `'Question: ... SQLQuery: ...'` | Chat models (unlike older completion models) echo the prompt back instead of just continuing after `SQLQuery:` | `_clean_sql()` now scans for the first real SQL keyword (`SELECT`/`SHOW`/etc.) and discards everything before it, regardless of what the model prepends |
| CSV/result showed a raw Python dict string instead of a table | `SQLDatabase.run()` sometimes returns a stringified result instead of structured rows | Execute queries directly via a SQLAlchemy engine connection (`conn.execute(text(sql))`) instead of `db.run()` |
| Last message + results vanished after clicking "Download CSV" | Two separate render paths (one for the "just asked" message, one for history) — the live one disappeared on the rerun triggered by the download click | Single rendering pass: compute the result, append to `session_state.history`, then render everything from `session_state` in one loop |

---

## 5. Prerequisites

1. **Python 3.10+**
2. **MySQL Server** with a database you want to query
3. **Ollama** — [ollama.com/download](https://ollama.com/download), then:
   ```bash
   ollama pull llama3.1
   ```

---

## 6. Installation

```bash
cd queryagent
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
```

Edit `.env` with your real values:
```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=your_database

OLLAMA_MODEL=llama3.1
OLLAMA_BASE_URL=http://localhost:11434

READ_ONLY_MODE=true
```

Make sure Ollama is running (`ollama serve`, or it auto-starts as a background service).

---

## 7. Running QueryAgent

```bash
streamlit run app.py
```

Opens at `http://localhost:8501`. Ask questions like:
> "What is the total order amount for each customer?"
> "Which customer has spent the most money in total?"

Every result table has a **⬇️ Download CSV** button.

---

## 8. Query logs

Every question is recorded in `logs/query_log.jsonl` — one JSON object per line:
```json
{"timestamp": "2026-08-02T14:03:11+00:00", "question": "...", "sql": "SELECT ...;", "row_count": 3, "duration_seconds": 2.41, "success": true, "error": null}
```

Inspect recent entries:
```powershell
Get-Content logs\query_log.jsonl -Tail 5
```

Load into pandas for analysis:
```python
import pandas as pd
df = pd.read_json("logs/query_log.jsonl", lines=True)
```

---

## 9. Extending the project (remaining roadmap ideas)

- **Safety hardening**: auto-enforce a `LIMIT` on generated queries, and connect using a
  dedicated read-only MySQL user (`GRANT SELECT ON ...`) rather than relying only on the
  app-level keyword filter in `is_read_only_query()`.
- **Better SQL accuracy**: swap `OLLAMA_MODEL` to `sqlcoder`, a model fine-tuned specifically
  for text-to-SQL — usually more reliable on joins/aggregations than general-purpose models.
- **Follow-up/memory questions**: let users ask "now break that down by month" without
  repeating full context (requires passing recent Q&A pairs into the prompt).
- **Response caching**: skip the LLM entirely for repeated questions.
- **Scheduled reports**: run saved questions on a schedule and email/Slack the results.
- **Authentication**: add login before exposing the app beyond your local machine.

---

## 10. Troubleshooting

See `docs/SETUP_GUIDE.md` for the full troubleshooting guide, and §4 above for issues already
solved during this project's setup.
