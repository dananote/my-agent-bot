"""LLM(Google Gemini) 호출 추상화 + 다중 API 키 failover.

.env 에 키를 여러 개 등록하면 (`GOOGLE_API_KEYS=k1,k2,k3`)
429(한도 초과) 발생 시 자동으로 다음 키로 전환한다.

v2에서 Ollama/OpenAI/사내 LLM으로 교체할 때 이 파일만 수정하면 된다.
"""
import logging

from google import genai
from google.genai import errors, types

from src.config import (
    GEMINI_CHAT_MODEL,
    GEMINI_EMBED_DIM,
    GEMINI_EMBED_MODEL,
    GOOGLE_API_KEYS,
)

log = logging.getLogger(__name__)

_clients: list[genai.Client] = [genai.Client(api_key=k) for k in GOOGLE_API_KEYS]
_current_idx: int = 0
_exhausted: set[int] = set()  # 이 프로세스에서 한도 소진된 키 인덱스


def _is_rate_limit(e: Exception) -> bool:
    if isinstance(e, errors.ClientError):
        return getattr(e, "code", None) == 429
    return False


def _switch_to_next() -> bool:
    """현재 키를 소진으로 표시하고 다음 사용 가능한 키로 이동."""
    global _current_idx
    _exhausted.add(_current_idx)
    log.warning("API key #%d 한도 소진(429). 다음 키 탐색", _current_idx)
    for i in range(len(_clients)):
        if i not in _exhausted:
            _current_idx = i
            log.info("API key #%d 로 전환", i)
            return True
    return False


def _call_with_failover(fn):
    """fn(client) 호출. 429면 다음 키로 자동 전환 후 재시도."""
    while True:
        try:
            return fn(_clients[_current_idx])
        except Exception as e:
            if _is_rate_limit(e):
                if _switch_to_next():
                    continue
                log.error("모든 API 키 한도 소진 (%d개)", len(_clients))
                raise
            raise


def ask_llm(prompt: str, *, system: str | None = None) -> str:
    """프롬프트를 Gemini에 보내고 답변 텍스트를 돌려준다."""
    config = (
        types.GenerateContentConfig(system_instruction=system) if system else None
    )

    def call(c: genai.Client) -> str:
        return c.models.generate_content(
            model=GEMINI_CHAT_MODEL,
            contents=prompt,
            config=config,
        ).text

    return _call_with_failover(call)


def embed(text: str) -> list[float]:
    """텍스트를 GEMINI_EMBED_DIM 차원 임베딩 벡터로 변환."""
    config = types.EmbedContentConfig(output_dimensionality=GEMINI_EMBED_DIM)

    def call(c: genai.Client) -> list[float]:
        return list(
            c.models.embed_content(
                model=GEMINI_EMBED_MODEL,
                contents=text,
                config=config,
            ).embeddings[0].values
        )

    return _call_with_failover(call)


def key_status() -> dict:
    """진단/로그용 — 현재 어떤 키를 쓰는지/소진 상태."""
    return {
        "total": len(_clients),
        "current": _current_idx,
        "exhausted": sorted(_exhausted),
    }
