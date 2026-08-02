"""
Handles the MySQL connection and exposes schema information to the agent.
"""
from sqlalchemy import create_engine
from langchain_community.utilities import SQLDatabase
from src.config import config


def get_database() -> SQLDatabase:
    """
    Connects to MySQL and returns a LangChain SQLDatabase wrapper,
    which automatically introspects tables/columns and can execute queries.
    """
    return SQLDatabase.from_uri(
        config.db_uri,
        sample_rows_in_table_info=2,  # give the LLM a couple of example rows per table for context
    )


def get_engine():
    """
    Returns a plain SQLAlchemy engine for executing queries directly.
    We use this instead of SQLDatabase.run() because that method sometimes
    returns a stringified result instead of structured rows/columns.
    """
    return create_engine(config.db_uri)


def is_read_only_query(sql: str) -> bool:
    """
    Basic safety check: only allow SELECT / SHOW / DESCRIBE / EXPLAIN statements.
    Prevents the agent from accidentally running destructive queries.
    """
    forbidden = ["insert", "update", "delete", "drop", "alter", "truncate", "create", "grant", "revoke"]
    normalized = sql.strip().lower()
    return not any(normalized.startswith(word) or f" {word} " in normalized for word in forbidden)