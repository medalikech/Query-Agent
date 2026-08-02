# Architecture Notes

## Why LangChain's `create_sql_query_chain`?

Rather than hand-rolling prompt engineering for "here's my schema, write me SQL," LangChain's
`create_sql_query_chain` already:
- Pulls table/column definitions (and sample rows) from the `SQLDatabase` object
- Formats them into a prompt template tuned for SQL generation
- Adapts the prompt slightly per SQL dialect (MySQL vs Postgres vs SQLite)

This means `src/agent.py` stays thin — most of the heavy lifting is delegated to a
well-tested LangChain component, and you only need to worry about *your* business logic
(safety checks, summarization, UI).

## Why a local model via Ollama?

Since data privacy mattered for this build (no query text or schema leaves your machine),
Ollama runs the model locally and exposes an OpenAI-compatible-ish local API on
`http://localhost:11434`. `langchain-ollama`'s `ChatOllama` talks to it directly.

**Model choice matters a lot for SQL accuracy:**
- `llama3.1` (8B): decent general reasoning, works but can make schema-reference mistakes on complex joins.
- `sqlcoder` (7B/15B, by Defog): fine-tuned specifically for text-to-SQL, generally much more
  reliable SQL syntax and column references, but weaker for the natural-language summary step.
- `mistral` / `qwen2.5-coder`: also good coding-oriented alternatives worth benchmarking.

A common pattern once you're comfortable: use `sqlcoder` for **SQL generation** and a general
model (or the same one) for the **natural language summary** step, since these are different
skills.

## Data flow in detail

1. `SQLDatabase.from_uri()` connects once at startup and caches the schema (via `sample_rows_in_table_info`,
   it also grabs a couple of real rows per table — this hugely improves the LLM's ability to
   pick the right columns and understand data formats, e.g. date formats, enum values).
2. `create_sql_query_chain` builds a prompt like:
   ```
   Given an input question, create a syntactically correct MySQL query...
   Only use the following tables: <schema + sample rows>
   Question: {question}
   SQLQuery:
   ```
3. The LLM's raw output is cleaned (`_clean_sql`) to strip markdown fences / prefixes some
   models like to add.
4. `is_read_only_query()` performs a simple keyword-based safety check before execution —
   this is a first line of defense, **not** a substitute for a properly permissioned, read-only
   MySQL user (see Setup Guide, "Production hardening").
5. `db.run(sql, fetch="all", include_columns=True)` executes and returns rows as dicts,
   which get converted into a pandas DataFrame for the UI.
6. Optionally, `summarize()` makes a second, cheap LLM call to turn the raw rows into a
   one-line plain-language answer.

## Known limitations of this basic version

- No conversation memory — every question is independent (no "and what about last year?" follow-ups).
- Simple keyword-based SQL safety check — not a full SQL parser, so it's a first layer, not a security boundary.
- No caching — identical questions re-run the full pipeline every time.
- No support for very large result sets (no pagination) — consider adding `LIMIT` enforcement for production.
