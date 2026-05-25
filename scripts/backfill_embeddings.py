"""embedding_json 이 비어있는 기존 메모에 임베딩을 채워넣는다.

사용: .venv/bin/python -m scripts.backfill_embeddings
"""
import json
import sqlite3

from src import llm, memo_store
from src.config import DB_PATH


def main() -> None:
    memo_store.init()

    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, content FROM memos WHERE embedding_json = ''"
        ).fetchall()

        print(f"임베딩 backfill 대상: {len(rows)}개")
        for mid, content in rows:
            emb = llm.embed(content)
            conn.execute(
                "UPDATE memos SET embedding_json = ? WHERE id = ?",
                (json.dumps(emb), mid),
            )
            print(f"  #{mid} → {len(emb)}차원 임베딩 저장 ({content[:40]})")

    print("✅ 완료")


if __name__ == "__main__":
    main()
