"""CLI 검색 테스트 — Slack 없이 검색 동작만 검증.

사용:
  .venv/bin/python -m scripts.search_cli "쿼리 문장"
  .venv/bin/python -m scripts.search_cli "쿼리 문장" U05XXXXXXX
"""
import sqlite3
import sys

from src import memo_store, search
from src.config import DB_PATH


def main() -> None:
    if len(sys.argv) < 2:
        print('사용: .venv/bin/python -m scripts.search_cli "쿼리 문장" [user_id]')
        sys.exit(1)

    memo_store.init()
    query = sys.argv[1]

    if len(sys.argv) >= 3:
        user_id = sys.argv[2]
    else:
        with sqlite3.connect(DB_PATH) as conn:
            users = [r[0] for r in conn.execute("SELECT DISTINCT user_id FROM memos")]
        if len(users) == 1:
            user_id = users[0]
            print(f"(자동 user_id: {user_id})")
        elif not users:
            print("DB에 메모가 없습니다.")
            sys.exit(1)
        else:
            print(f"여러 user가 있어요. 직접 명시해주세요: {users}")
            sys.exit(1)

    hits = search.top_k(query, user_id=user_id, k=5)
    print(f"\n쿼리: {query!r}")
    if not hits:
        print("결과 없음 (임베딩 채워진 메모가 없을 수 있음. backfill 실행했는지 확인)")
        return

    print(f"top-{len(hits)} 결과:")
    for h in hits:
        preview = h.memo.content if len(h.memo.content) <= 60 else h.memo.content[:60] + "…"
        print(f"  [{h.score:.3f}]  #{h.memo.id}  {preview}")


if __name__ == "__main__":
    main()
