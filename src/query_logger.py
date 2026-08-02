"""
Logs every QueryAgent interaction (question, generated SQL, outcome) to a
local JSONL file for auditing and debugging. One JSON object per line.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

LOG_DIR = Path("logs")
LOG_FILE = LOG_DIR / "query_log.jsonl"


def log_interaction(
    question: str,
    sql: str,
    row_count: int,
    duration_seconds: float,
    error: str | None = None,
) -> None:
    LOG_DIR.mkdir(exist_ok=True)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "question": question,
        "sql": sql,
        "row_count": row_count,
        "duration_seconds": round(duration_seconds, 3),
        "success": error is None,
        "error": error,
    }
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")