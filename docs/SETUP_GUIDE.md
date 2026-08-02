# Step-by-Step Setup Guide

Follow these steps in order. Each step includes a way to verify it worked before moving on.

## Step 1 — Install Python 3.10+

```bash
python --version
```
Should print `3.10` or higher. If not, install from python.org.

## Step 2 — Install and start MySQL

If you don't already have MySQL running, install it (e.g. via your OS package manager, or
Docker: `docker run --name qa-mysql -e MYSQL_ROOT_PASSWORD=yourpassword -p 3306:3306 -d mysql:8`).

Verify you can connect:
```bash
mysql -h localhost -u root -p
```

Make sure you have a database with at least a couple of tables — QueryAgent needs real schema
to work against. If you're just testing, you can load a sample dataset (e.g. the classic
`sakila` or `employees` sample MySQL databases, easy to find via a quick search).

## Step 3 — Install Ollama and pull a model

Download from [ollama.com/download](https://ollama.com/download), then:
```bash
ollama pull llama3.1
ollama run llama3.1 "hello"   # quick sanity check
```
If that prints a response, Ollama is working.

## Step 4 — Set up the project

```bash
cd queryagent
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your real MySQL credentials and database name.

## Step 5 — Run it

```bash
streamlit run app.py
```

A browser tab should open at `http://localhost:8501`. Try asking something simple first, like:
> "List the first 5 rows of [some table you know exists]"

If that works, you're fully wired up. Then try a real analytical question.

---

## Troubleshooting

**"Couldn't connect to the database"**
- Double check `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` in `.env`.
- Confirm MySQL is running: `mysqladmin -u root -p status`
- If MySQL is in Docker, make sure the port is actually published (`-p 3306:3306`).

**"Couldn't connect to... the local LLM"**
- Make sure Ollama is running: `ollama serve` (or check it's running as a background service).
- Confirm the model is pulled: `ollama list` should show your model.
- Check `OLLAMA_BASE_URL` in `.env` matches where Ollama is listening (default `http://localhost:11434`).

**Generated SQL is wrong / references columns that don't exist**
- Try a more SQL-specialized model: `ollama pull sqlcoder` and set `OLLAMA_MODEL=sqlcoder` in `.env`.
- Make sure your table/column names are descriptive — cryptic names (e.g. `tbl_a`, `col1`) make
  it much harder for any LLM to guess correctly. Consider adding MySQL column comments; you can
  extend `src/db.py` to include those in the schema context.
- Increase `sample_rows_in_table_info` in `src/db.py` (e.g. to 3-5) so the model sees more example data.

**Query runs but is very slow**
- Local models on CPU-only machines can be slow (10-60s per response is normal without a GPU).
- Try a smaller model (e.g. a quantized 7B variant) if speed matters more than accuracy.

**"Blocked: only read-only (SELECT) queries are allowed"**
- This is expected behavior if the LLM tried to generate something other than a SELECT.
  Rephrase your question, or if you genuinely need write access, set `READ_ONLY_MODE=false`
  in `.env` — but see the production hardening note below first.

---

## Production hardening (before giving this to real users)

1. **Use a dedicated, read-only MySQL user** for the app's DB connection, instead of relying only
   on the app-level `is_read_only_query()` check:
   ```sql
   CREATE USER 'queryagent'@'%' IDENTIFIED BY 'strong_password';
   GRANT SELECT ON your_database.* TO 'queryagent'@'%';
   ```
2. **Add a `LIMIT`** to generated queries automatically if the LLM doesn't include one, to avoid
   accidentally pulling millions of rows.
3. **Log every generated query** (question, SQL, timestamp, user) for auditability.
4. **Rate-limit** requests per user to control LLM/DB load.
5. **Add authentication** to the Streamlit app (e.g. `streamlit-authenticator`) before exposing
   it beyond your local machine.
