"""RAG 응답 파이프라인 (HyDE 적용).

흐름:
  1. (HyDE) 질문 → LLM이 가상 답변 생성
  2. 가상 답변을 임베딩 → top-k 메모 검색
  3. 점수 임계치 통과한 메모만 추리기
  4. 프롬프트 합성 (시스템 + 검색결과 + 원래 질문)
  5. Gemini 호출 → 답변
  6. 답변 + 근거 메모 id 포맷팅
"""
from dataclasses import dataclass

from src import llm, search

# HyDE로 쿼리가 풍부해져 점수가 더 잘 분포함 → 0.65 → 0.55 로 완화
SCORE_THRESHOLD = 0.55
MAX_CONTEXT_MEMOS = 5

SYSTEM_PROMPT = (
    "너는 사용자의 개인 메모를 기반으로 답하는 비서야.\n"
    "아래 '검색된 메모' 안에 답의 근거가 없으면 절대 추측하지 말고 "
    "'저장된 메모에서 근거를 찾지 못했어요' 라고만 답해.\n"
    "메모에 있는 사실만 사용해서 한국어로 간결하게 답해.\n"
    "답변 끝줄에 사용한 메모 id를 정확히 다음 형식으로 적어:  근거: #3, #7"
)

HYDE_PROMPT = (
    "다음 질문에 대해, 실제 답변이 될 만한 가상의 답변을 1~3 문장으로 한국어로 작성해줘.\n"
    "사실 여부는 중요하지 않고, 그럴듯한 어휘와 형태로 답이 어떻게 생겼을지만 보여줘.\n"
    "답변 외 다른 말 없이 답변만 출력.\n"
    "질문: {query}"
)


@dataclass
class RagResult:
    answer: str
    cited_ids: list[int]
    debug_hits: list[search.SearchHit]
    hyde_text: str


def _hyde(query: str) -> str:
    try:
        out = llm.ask_llm(HYDE_PROMPT.format(query=query)).strip()
        return out or query
    except Exception:
        return query  # LLM 실패 시 원 쿼리로 fallback


def _format_context(hits: list[search.SearchHit]) -> str:
    lines = []
    for h in hits:
        date = h.memo.created_at[:10] if h.memo.created_at else "-"
        lines.append(f"#{h.memo.id} ({date}): {h.memo.content}")
    return "\n".join(lines)


def answer(question: str, *, user_id: str) -> RagResult:
    hyde_text = _hyde(question)
    hits = search.top_k(hyde_text, user_id=user_id, k=MAX_CONTEXT_MEMOS)
    relevant = [h for h in hits if h.score >= SCORE_THRESHOLD]

    if not relevant:
        return RagResult(
            answer="🤷 저장된 메모에서 근거를 찾지 못했어요.",
            cited_ids=[],
            debug_hits=hits,
            hyde_text=hyde_text,
        )

    context = _format_context(relevant)
    prompt = f"[검색된 메모]\n{context}\n\n[질문]\n{question}"
    text = llm.ask_llm(prompt, system=SYSTEM_PROMPT)

    return RagResult(
        answer=text.strip(),
        cited_ids=[h.memo.id for h in relevant],
        debug_hits=hits,
        hyde_text=hyde_text,
    )
