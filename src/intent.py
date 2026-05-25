"""자동 의도 분류 — 자유 텍스트가 메모 저장(save)인지 정보 조회(ask)인지 판별.

흐름:
  1. 어미/단서 휴리스틱으로 확신 가능하면 즉시 결정
  2. 휴리스틱이 애매하면 LLM에게 분류 위임
  3. LLM 실패 시 'ask' 로 fallback
     ('save'로 잘못 판단하면 사용자가 모르게 메모가 쌓이지만,
      'ask'로 잘못 판단하면 "근거 없음" 응답을 받고 사용자가 즉시 재시도 가능)
"""
import re
from typing import Literal

Intent = Literal["save", "ask"]

# 의문사/요청 단서 — 질문 의도
_ASK_KEYWORDS = re.compile(
    r"(뭐|뭘|뭣|무엇|어떻게|어떡|언제|어디|누구|왜|몇|어떤|어쩌)"
)
_ASK_REQUEST = re.compile(
    r"(좀\s*$|줘$|어줘|보여줘|봐줘|알려|찾아|추천)"
)

# 평서/의지/계획 어미 — 저장 의도
_SAVE_ENDINGS = re.compile(
    r"("
    r"해야돼|해야된다|해야해|해야지|해야 함|"
    r"할게|할 게|할거야|할 거야|할래|할\s*예정|"
    r"예정$|예정이다|예정임|"
    r"했어$|했음$|했다$|"
    r"기록|메모"
    r")$"
)


def classify_heuristic(text: str) -> Intent | None:
    """확신 가능하면 'save' 또는 'ask', 애매하면 None."""
    t = text.strip()
    if not t:
        return "ask"

    if t.endswith("?") or t.endswith("？"):
        return "ask"

    if _ASK_KEYWORDS.search(t) or _ASK_REQUEST.search(t):
        return "ask"

    if _SAVE_ENDINGS.search(t):
        return "save"

    if t.endswith(("다", "음", "함", ".")):
        return "save"

    return None


_LLM_PROMPT = (
    "다음 한국어 문장의 의도를 분류해. 반드시 한 단어만 답해: SAVE 또는 ASK\n"
    "- SAVE: 정보를 기록/저장하려는 의도 (사실 진술, 일정, 평서문)\n"
    "- ASK: 정보를 묻거나 답을 요청하는 의도 (질문, 명령, 부탁)\n"
    "문장: {text}\n"
    "답:"
)


def classify_llm(text: str) -> Intent:
    """LLM에게 분류 위임. 한 단어 응답."""
    from src import llm  # 순환 임포트 회피
    raw = llm.ask_llm(_LLM_PROMPT.format(text=text)).strip().upper()
    return "save" if "SAVE" in raw else "ask"


def classify(text: str) -> Intent:
    """휴리스틱 우선, 애매하면 LLM, 실패하면 ask."""
    h = classify_heuristic(text)
    if h is not None:
        return h
    try:
        return classify_llm(text)
    except Exception:
        return "ask"
