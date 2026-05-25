"""벡터 유사도 기반 메모 검색.

저장된 모든 메모와 쿼리의 cosine similarity를 계산해 top-k를 반환한다.
v1은 메모 수가 적어 전수 계산으로 충분. 수만 개 이상이면 v2에서 벡터DB 도입.
"""
import json
from dataclasses import dataclass

import numpy as np

from src import llm, memo_store


@dataclass
class SearchHit:
    memo: memo_store.Memo
    score: float


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def top_k(query: str, *, user_id: str, k: int = 5) -> list[SearchHit]:
    qvec = np.array(llm.embed(query), dtype=np.float32)

    hits: list[SearchHit] = []
    for m in memo_store.list_all(user_id=user_id):
        if not m.embedding_json:
            continue
        mvec = np.array(json.loads(m.embedding_json), dtype=np.float32)
        hits.append(SearchHit(memo=m, score=_cosine(qvec, mvec)))

    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:k]
