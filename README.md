# 🤖 Slack 개인 메모 RAG 봇 (v1)

Slack DM에 메모를 저장하고, 나중에 질문하면 저장된 메모를 근거로 답하는 개인 비서.
사내 RAG 챗봇 구축을 위한 **학습용 베타** — RAG 파이프라인 전체를 직접 손으로 짠 축소판.

## 무엇이 들어있나
- Slack Bot (Socket Mode)
- Google Gemini API (응답: `gemini-2.5-flash`, 임베딩: `gemini-embedding-001` @ 768d)
- SQLite (메모 본문 + JSON 직렬화한 임베딩)
- numpy로 cosine 유사도 top-k 검색 (별도 벡터DB 없음)
- 검색된 메모를 프롬프트에 주입하는 RAG 파이프라인
- 답변 끝에 근거 메모 id 표시 (`📎 근거: #3, #5`)

## 빠른 시작

```bash
# 1) 의존성
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2) 환경변수
cp .env.example .env   # 이후 .env 의 토큰/키 값 채우기

# 3) 봇 실행
python -m src.app
```

## 환경변수 (`.env`)

| 변수 | 의미 |
|---|---|
| `SLACK_BOT_TOKEN` | Bot User OAuth Token (`xoxb-...`) |
| `SLACK_APP_TOKEN` | App-Level Token, scope `connections:write` (`xapp-...`) |
| `GOOGLE_API_KEY` | Google AI Studio API 키 |
| `GEMINI_CHAT_MODEL` | 응답 모델 (기본 `gemini-2.5-flash`) |
| `GEMINI_EMBED_MODEL` | 임베딩 모델 (기본 `gemini-embedding-001`) |
| `GEMINI_EMBED_DIM` | 임베딩 차원 (기본 768) |
| `DB_PATH` | SQLite 파일 경로 |

## Slack App 설정 요점
- **Socket Mode** ON
- **OAuth & Permissions → Bot Token Scopes**: `chat:write`, `im:history`
- **Event Subscriptions → Subscribe to bot events**: `message.im`
- **App-Level Token** scope: `connections:write`
- 변경 후 **Install App → Reinstall to Workspace** 잊지 말 것

## Slack 명령어

| 입력 | 동작 |
|---|---|
| `저장: 내용` 또는 `기억해: 내용` | 메모 저장 (임베딩 자동 생성) |
| `목록` | 최근 10개 메모 표시 |
| `삭제: 3` | id로 메모 삭제 |
| 그 외 자유 텍스트 | RAG 응답 — 저장된 메모 기반으로 답변 + 근거 표시 |

## 프로젝트 구조

```
chat-bot/
├── src/
│   ├── app.py            # Slack Bolt 진입점 + 이벤트 핸들러
│   ├── config.py         # .env 로드 + SSL 설정
│   ├── commands.py       # 명령어 파서 (저장/목록/삭제/freeform)
│   ├── memo_store.py     # SQLite CRUD
│   ├── llm.py            # Gemini 호출 (ask_llm, embed)
│   ├── search.py         # cosine top-k 검색
│   └── rag.py            # 검색 결과 + 질문 → LLM 응답
├── scripts/
│   ├── backfill_embeddings.py  # 임베딩 없는 기존 메모 채우기
│   └── search_cli.py           # Slack 없이 검색 테스트
├── data/                 # SQLite DB (gitignore)
├── .env / .env.example
└── requirements.txt
```

## 유용한 CLI

```bash
# 기존 메모에 임베딩 일괄 채우기 (모델/차원 변경 시 유용)
.venv/bin/python -m scripts.backfill_embeddings

# 검색 동작만 따로 확인
.venv/bin/python -m scripts.search_cli "내일 회의 일정"
```

## 튜닝 포인트
- `src/rag.py:SCORE_THRESHOLD` (기본 0.65)
  - 너무 자주 "근거 없음" → 0.55~0.6으로 낮추기
  - 무관한 메모를 끌어옴 → 0.7로 높이기
- `src/rag.py:MAX_CONTEXT_MEMOS` — 한 번에 LLM에 넘길 메모 수
- `src/rag.py:SYSTEM_PROMPT` — 봇 페르소나/가드 문구

## 트러블슈팅

| 증상 | 해결 |
|---|---|
| `SSL: CERTIFICATE_VERIFY_FAILED` | `pip install certifi` 후 재실행. Homebrew Python 흔한 이슈. |
| Slack DM 보내도 봇 무응답 | (1) `message.im` Event 구독, (2) Install App → **Reinstall** 했는지 확인 |
| `models/text-embedding-004 not found` | 새 `google-genai` SDK는 `gemini-embedding-001` 사용 |
| `503 UNAVAILABLE` | Gemini 일시 과부하. 30초 후 재시도. |
| "근거 없음" 만 자꾸 나옴 | 임계치(0.65) 조정 또는 메모 늘리기 |
| 메모는 있는데 검색에 안 잡힘 | `embedding_json` 비어있을 가능성 → backfill 스크립트 실행 |

## 학습용으로 의도적으로 *안* 한 것들 (v2 후보)

- ChromaDB / pgvector 같은 별도 벡터DB — 메모 수가 적을 때 굳이 필요 없음
- 클라우드 배포 (Events API HTTP) — Socket Mode 가 학습용엔 충분
- 다중 사용자 격리 (`user_id` 필터만 있고 인증/권한 없음)
- 의도 분류 LLM — 명시적 명령어로 충분
- Slack slash command — DM 키워드로 충분
- 사내 API/DB 인덱싱 — 진짜 사내 챗봇의 본 게임. v2에서.

## 보안 메모
- v1은 메모/질문이 **Google API로 전송됨**. 개인정보/사내 데이터는 절대 입력 금지.
- v2(사내 챗봇) 전환 시 로컬 LLM(Ollama) 또는 사내 LLM API 필수 검토.
