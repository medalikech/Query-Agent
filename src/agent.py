"""
QueryAgent core: turns a natural language question into a SQL query,
executes it safely against MySQL, and returns results + an explanation.
"""
import time
from dataclasses import dataclass

from langchain_ollama import ChatOllama
from langchain_classic.chains import create_sql_query_chain
from langchain_core.prompts import PromptTemplate

from src.config import config
from src.db import get_database, get_engine, is_read_only_query
from src.query_logger import log_interaction


@dataclass
class QueryResult:
    question: str
    sql: str
    rows: list
    columns: list
    error: str | None = None


class QueryAgent:
    def __init__(self):
        self.db = get_database()
        self.engine = get_engine()
        self.llm = ChatOllama(
            model=config.OLLAMA_MODEL,
            base_url=config.OLLAMA_BASE_URL,
            temperature=0,  # deterministic SQL generation
        )
        # LangChain's built-in chain: takes schema + question -> SQL string
        self.sql_chain = create_sql_query_chain(self.llm, self.db)

    def ask(self, question: str) -> QueryResult:
        start = time.time()

        # 1. Generate SQL from the natural language question
        try:
            raw_sql = self.sql_chain.invoke({"question": question})
        except Exception as e:
            log_interaction(question, "", 0, time.time() - start, error=f"SQL generation failed: {e}")
            return QueryResult(question=question, sql="", rows=[], columns=[], error=f"SQL generation failed: {e}")

        sql = self._clean_sql(raw_sql)

        # 2. Safety check
        if config.READ_ONLY_MODE and not is_read_only_query(sql):
            err = "Blocked: only read-only (SELECT) queries are allowed in READ_ONLY_MODE."
            log_interaction(question, sql, 0, time.time() - start, error=err)
            return QueryResult(question=question, sql=sql, rows=[], columns=[], error=err)

        # 3. Execute
        try:
            from sqlalchemy import text
            with self.engine.connect() as conn:
                cursor = conn.execute(text(sql))
                columns = list(cursor.keys())
                rows = [list(r) for r in cursor.fetchall()]
        except Exception as e:
            err = f"Query execution failed: {e}"
            log_interaction(question, sql, 0, time.time() - start, error=err)
            return QueryResult(question=question, sql=sql, rows=[], columns=[], error=err)

        log_interaction(question, sql, len(rows), time.time() - start)
        return QueryResult(question=question, sql=sql, rows=rows, columns=columns)

    def summarize(self, result: QueryResult) -> str:
        """Optional: ask the LLM to explain the results in plain language."""
        if result.error or not result.rows:
            return "No results to summarize."
        prompt = PromptTemplate.from_template(
            "Question: {question}\nSQL: {sql}\nResults (first rows): {rows}\n\n"
            "In 1-2 sentences, answer the original question in plain, friendly language."
        )
        chain = prompt | self.llm
        response = chain.invoke({
            "question": result.question,
            "sql": result.sql,
            "rows": result.rows[:5],
        })
        return response.content if hasattr(response, "content") else str(response)

    @staticmethod
    def _clean_sql(raw_sql: str) -> str:
        """
        Extract just the SQL statement from the model's raw output.
        Chat models are unreliable about *how* they preface the query — sometimes
        'SQLQuery: <sql>', sometimes 'Question: ...\n<sql>' with no marker at all.
        So instead of looking for a specific marker, we find the first actual SQL
        keyword (SELECT/SHOW/DESCRIBE/EXPLAIN/WITH) and cut everything before it.
        """
        import re

        sql = raw_sql.strip()
        sql = sql.replace("```sql", "").replace("```", "")

        match = re.search(r"\b(select|show|describe|explain|with)\b", sql, re.IGNORECASE)
        if match:
            sql = sql[match.start():]

        sql = sql.strip()
        # If the model kept chatting after the query, cut at the first semicolon
        if ";" in sql:
            sql = sql.split(";")[0]
        return sql.strip() + ";"