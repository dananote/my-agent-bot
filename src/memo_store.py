"""SQLite 기반 메모 저장소."""
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from src.config import DB_PATH


@dataclass
class Memo:
    id: int
    user_id: str
    content: str
    embedding_json: str
    created_at: str


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init() -> None:
    """앱 시작 시 1회 호출. 테이블이 없으면 생성."""
    with _connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS memos (
          id              INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id         TEXT NOT NULL,
          content         TEXT NOT NULL,
          embedding_json  TEXT NOT NULL DEFAULT '',
          source_channel  TEXT,
          source_ts       TEXT,
          created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_memos_user ON memos(user_id);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_memos_src
          ON memos(source_channel, source_ts);
        """)


def save(
    *,
    user_id: str,
    content: str,
    embedding_json: str = "",
    source_channel: str | None = None,
    source_ts: str | None = None,
) -> int | None:
    """저장 성공 시 새 id 반환. (source_channel, source_ts) 중복이면 None."""
    with _connect() as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO memos
                  (user_id, content, embedding_json, source_channel, source_ts)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, content, embedding_json, source_channel, source_ts),
            )
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None  # 같은 source_ts 재전송


def list_all(user_id: str) -> list[Memo]:
    """검색용 — 해당 user의 모든 메모(임베딩 포함) 반환."""
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, content, embedding_json, created_at
            FROM memos
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchall()
    return [Memo(**dict(r)) for r in rows]


def list_recent(user_id: str, limit: int = 10) -> list[Memo]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, content, embedding_json, created_at
            FROM memos
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return [Memo(**dict(r)) for r in rows]


def delete(memo_id: int, user_id: str) -> bool:
    """삭제 성공 여부. 다른 user 메모는 못 지움."""
    with _connect() as conn:
        cur = conn.execute(
            "DELETE FROM memos WHERE id = ? AND user_id = ?",
            (memo_id, user_id),
        )
        return cur.rowcount > 0
