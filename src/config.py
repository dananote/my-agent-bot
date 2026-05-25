"""환경변수 로드 — 다른 모듈은 여기서 값을 가져온다."""
import os
from pathlib import Path
import certifi
from dotenv import load_dotenv

# Homebrew Python에 CA 번들 경로 알려주기 (SSL 검증 에러 방지)
os.environ.setdefault("SSL_CERT_FILE", certifi.where())

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

SLACK_BOT_TOKEN = os.environ["SLACK_BOT_TOKEN"]
SLACK_APP_TOKEN = os.environ["SLACK_APP_TOKEN"]

# Gemini API 키 — 여러 키를 등록하면 429 발생 시 자동 failover.
#   GOOGLE_API_KEYS=key1,key2,key3  (쉼표 구분, 다수)
#   GOOGLE_API_KEY=key              (단일, 호환)
_keys_csv = os.environ.get("GOOGLE_API_KEYS", "").strip()
_single_key = os.environ.get("GOOGLE_API_KEY", "").strip()
if _keys_csv:
    GOOGLE_API_KEYS = [k.strip() for k in _keys_csv.split(",") if k.strip()]
elif _single_key:
    GOOGLE_API_KEYS = [_single_key]
else:
    raise RuntimeError(
        ".env 에 GOOGLE_API_KEY 또는 GOOGLE_API_KEYS 중 하나는 있어야 합니다."
    )
GOOGLE_API_KEY = GOOGLE_API_KEYS[0]  # 단일 키 시절 호환

GEMINI_CHAT_MODEL = os.environ.get("GEMINI_CHAT_MODEL", "gemini-2.5-flash")
GEMINI_EMBED_MODEL = os.environ.get("GEMINI_EMBED_MODEL", "gemini-embedding-001")
GEMINI_EMBED_DIM = int(os.environ.get("GEMINI_EMBED_DIM", "768"))

DB_PATH = ROOT / os.environ.get("DB_PATH", "./data/memos.db").lstrip("./")
