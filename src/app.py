"""Slack 봇 진입점."""
import json
import logging

from google.genai import errors as genai_errors
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from src import commands, intent, llm, memo_store, rag
from src.config import (
    GEMINI_CHAT_MODEL,
    GEMINI_EMBED_DIM,
    GEMINI_EMBED_MODEL,
    SLACK_APP_TOKEN,
    SLACK_BOT_TOKEN,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

memo_store.init()

app = App(token=SLACK_BOT_TOKEN)


def _friendly_llm_error(e: Exception) -> str:
    if isinstance(e, genai_errors.ServerError):
        return "⚠️ Gemini가 잠시 과부하 상태예요 (503). 30초 후 다시 시도해주세요."
    if isinstance(e, genai_errors.ClientError):
        code = getattr(e, "code", None)
        if code == 429:
            return "⚠️ Gemini 무료 한도(일 약 250회)를 초과했어요. 내일 다시 시도해주세요."
        if code in (401, 403):
            return "⚠️ Gemini API 키가 잘못됐거나 권한이 없어요. `.env`의 `GOOGLE_API_KEY` 확인해주세요."
        return f"⚠️ Gemini 호출 오류 (code {code}). 잠시 후 다시 시도해주세요."
    return f"⚠️ 처리 중 오류가 발생했어요: {type(e).__name__}"


def _save_memo(user, content, channel, ts, say, logger):
    if not content:
        say("⚠️ 저장할 내용이 비어있어요. `저장: 내일 회의 3시` 처럼 보내주세요.")
        return
    try:
        emb = llm.embed(content)
        emb_json = json.dumps(emb)
    except Exception as e:
        logger.exception("Embedding failed")
        say(_friendly_llm_error(e))
        return
    new_id = memo_store.save(
        user_id=user,
        content=content,
        embedding_json=emb_json,
        source_channel=channel,
        source_ts=ts,
    )
    if new_id is None:
        say("ℹ️ 같은 메시지를 이미 저장했어요. (중복 무시)")
    else:
        say(f"📝 메모 #{new_id} 저장됨 (임베딩 {len(emb)}차원)")


def _answer_question(user, question, say, logger):
    if not question:
        return
    try:
        result = rag.answer(question, user_id=user)
    except Exception as e:
        logger.exception("RAG call failed")
        say(_friendly_llm_error(e))
        return

    logger.info(
        "RAG q=%r hyde=%r hits=%s cited=%s",
        question,
        result.hyde_text[:80],
        [(h.memo.id, round(h.score, 3)) for h in result.debug_hits],
        result.cited_ids,
    )

    if result.cited_ids:
        cites = ", ".join(f"#{i}" for i in result.cited_ids)
        say(f"{result.answer}\n\n📎 근거: {cites}")
    else:
        say(result.answer)


@app.event("message")
def handle_message(event, say, logger):
    if event.get("channel_type") != "im":
        return
    if event.get("bot_id") or event.get("subtype") == "bot_message":
        return

    text = event.get("text", "").strip()
    user = event.get("user")
    channel = event.get("channel")
    ts = event.get("ts")
    logger.info(f"DM from {user}: {text!r}")

    cmd = commands.parse(text)

    if cmd.kind == "save":
        _save_memo(user, cmd.payload, channel, ts, say, logger)
        return

    if cmd.kind == "list":
        memos = memo_store.list_recent(user_id=user, limit=10)
        if not memos:
            say("📭 저장된 메모가 없어요. `저장: 내용` 또는 평서문(\"내일 회의 3시\")으로 메모를 남겨보세요.")
            return
        lines = ["📚 최근 메모"]
        for m in memos:
            preview = m.content if len(m.content) <= 60 else m.content[:60] + "…"
            lines.append(f"  #{m.id}  {m.created_at[:16]}  {preview}")
        say("\n".join(lines))
        return

    if cmd.kind == "delete":
        try:
            target_id = int(cmd.payload)
        except ValueError:
            say("⚠️ 삭제 형식: `삭제: 3` 처럼 숫자 id를 적어주세요.")
            return
        ok = memo_store.delete(target_id, user_id=user)
        say(f"🗑️ 메모 #{target_id} 삭제됨" if ok else f"❓ 메모 #{target_id} 못 찾음")
        return

    # freeform: 의도 자동 분류 → save 또는 ask
    intent_kind = intent.classify(cmd.payload)
    logger.info("Intent for %r: %s", cmd.payload, intent_kind)
    if intent_kind == "save":
        _save_memo(user, cmd.payload, channel, ts, say, logger)
    else:
        _answer_question(user, cmd.payload, say, logger)


if __name__ == "__main__":
    status = llm.key_status()
    log.info(
        "Bot 시작 | chat=%s | embed=%s (%dd) | RAG threshold=%s | API keys=%d",
        GEMINI_CHAT_MODEL,
        GEMINI_EMBED_MODEL,
        GEMINI_EMBED_DIM,
        rag.SCORE_THRESHOLD,
        status["total"],
    )
    print(f"⚡ Bot 시작. Gemini API 키 {status['total']}개. (종료: Ctrl+C)")
    SocketModeHandler(app, SLACK_APP_TOKEN).start()
