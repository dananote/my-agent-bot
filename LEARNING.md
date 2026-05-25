# 📚 Slack 메모 RAG 봇 — 학습 노트 + 환경 재현 가이드

> 이 문서는 학습용 베타 프로젝트의 **모든 설치 단계, 학습한 개념, 설계 의도, 실제로 막혔던 문제와 해결법**을 통합한 단일 문서입니다.
> 다른 컴퓨터에서 처음부터 환경을 다시 만들어 개발을 이어갈 때, 그리고 RAG 개념을 복습할 때 이 파일 하나만 보면 됩니다.

---

## 📑 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [환경 재현 — 다른 PC에서 처음부터](#2-환경-재현--다른-pc에서-처음부터)
3. [학습 — 각 단계별 무엇을 왜 어떻게](#3-학습--각-단계별-무엇을-왜-어떻게)
4. [코드 구조 (파일별 역할)](#4-코드-구조-파일별-역할)
5. [운영 노트](#5-운영-노트)
6. [실제로 막혔던 문제와 해결법](#6-실제로-막혔던-문제와-해결법)
7. [v2 로드맵 (사내 챗봇으로 갈 때)](#7-v2-로드맵-사내-챗봇으로-갈-때)

---

## 1. 프로젝트 개요

### 왜 만들었나
**최종 목표**: 사내 API/DB를 학습시킨 **RAG 기반 사내 챗봇** 구축.
**본 프로젝트(v1)**: 그 전에 RAG 파이프라인 전반을 **직접 손으로 구현하며 체득**하기 위한 축소판.

작동 시나리오:
- Slack 봇한테 DM으로 **메모를 남김** (`저장: 내일 회의 3시` 또는 평서문 그대로)
- 봇이 임베딩으로 변환해 SQLite에 저장
- 나중에 봇한테 **질문하면** (`내일 회의 뭐였지?`) 관련 메모를 검색해서 Gemini가 답변 생성
- 답변 끝에 **근거 메모 id 표시** (`📎 근거: #3, #5`)

### v1 의도적으로 제외한 것 (v2 후보)
- ❌ 클라우드 배포, 다중 사용자, 별도 벡터DB, slash command, 사내 데이터
- ❌ RAG 평가셋 (정확도 측정)
- ❌ 권한 필터링

이걸 *왜 안 했는지* 가 학습의 중요한 부분 — 각 단계에서 *해당 기능이 왜 필요한지* 를 체감한 다음 도입하는 게 효과적.

### 기술 선택 근거

| 선택 | 이유 |
|---|---|
| **Python + slack-bolt** | LLM 생태계 표준, Slack 공식 SDK |
| **Socket Mode** | 개발 PC에 공개 URL 없이 동작. 로컬 학습용 최적 |
| **Google Gemini API** | 무료 티어 존재, API 키 발급 1분, 카드 등록 불필요 |
| **SQLite + JSON 임베딩 + 수동 cosine** | "벡터DB가 왜 필요한가" 를 체감한 후 도입하기 위해 의도적 미사용. RAG 본질을 손으로 짜봄 |
| **명시적 명령어 + 자동 의도 분류 하이브리드** | LLM 분류 비용 절약 + 학습 가치 |
| **`ask_llm()` 인터페이스 추상화** | Gemini → Ollama/OpenAI/사내 LLM 교체 시 `src/llm.py` 한 파일만 수정 |

> ⚠️ **보안 노트**: v1은 메모/질문이 **Google API로 전송됨**. 개인정보/사내 데이터 절대 입력 금지. v2 사내 챗봇으로 갈 땐 로컬 LLM(Ollama) 또는 사내 LLM API 필수.

---

## 2. 환경 재현 — 다른 PC에서 처음부터

### A. 시스템 준비 (macOS 기준, 다른 OS는 주의사항 참조)

**1) Python 3.11 이상 설치**

macOS 기본 Python은 3.9.x 라 부족 (`typing` 신문법 등 미지원). Homebrew 또는 pyenv 사용.

**Homebrew 방식 (간단)**:
```bash
# Homebrew 없으면 먼저 설치
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Python 3.12 설치 (Apple Silicon: /opt/homebrew, Intel: /usr/local)
brew install python@3.12

# 확인
python3.12 --version   # Python 3.12.x
```

**⚠️ Apple Silicon 주의**: `/opt/homebrew` (정상) vs `/usr/local` (Rosetta) 두 곳에 brew가 설치돼 있으면 `which brew` 가 잘못된 걸 가리킬 수 있음. 이 경우 명시적으로 `/opt/homebrew/bin/brew install python@3.12` 사용.

**Linux/Windows**: `pyenv` 또는 공식 Python 설치 후 동일 진행.

**2) Git 설치**
```bash
git --version  # 보통 macOS는 기본 설치돼 있음
# 없으면 brew install git
```

---

### B. 외부 서비스 가입/토큰 발급 (사람이 직접 해야 함)

이 단계가 *자동화 불가능* 한 부분이라 가장 시간이 걸립니다.

#### B-1. Slack 워크스페이스
개인 학습용 워크스페이스를 새로 만들어도 됩니다 (무료).
- https://slack.com/get-started → Create a Workspace

#### B-2. Slack App 생성 및 토큰 2종 발급

1. **https://api.slack.com/apps** 접속 → **Create New App** → **From scratch**
2. 이름: 자유 (예: `my-memo-bot`), 워크스페이스 선택 → Create
3. 좌측 **Socket Mode** → **Enable Socket Mode** 토글 ON
4. 다이얼로그에서 App-Level Token 생성:
   - 이름: 자유 (예: `socket-token`)
   - Scope: **`connections:write`** 추가
   - Generate → 발급된 토큰 (`xapp-...`) 복사 → **`SLACK_APP_TOKEN`**
5. 좌측 **OAuth & Permissions** → 스크롤 다운 → **Scopes → Bot Token Scopes**:
   - `chat:write` 추가
   - `im:history` 추가
6. 좌측 **Event Subscriptions** → **Enable Events** 토글 ON
   - 스크롤 다운 → **Subscribe to bot events** → **Add Bot User Event** → **`message.im`** 추가
   - 페이지 맨 아래 노란 띠 **"Save Changes"** 버튼 클릭 (이거 못 찾으면 페이지 끝까지 스크롤)
7. 좌측 **App Home** → **Show Tabs** → **Messages Tab** 토글 ON, 그 아래 **"Allow users to send Slash commands and messages from the messages tab"** 체크
8. 좌측 **Install App** → **Install to Workspace** → 권한 허용
   - 발급된 **Bot User OAuth Token** (`xoxb-...`) 복사 → **`SLACK_BOT_TOKEN`**
9. (변경 사항이 있으면) **Install App → Reinstall to Workspace** 다시 실행

> 💡 **핵심 함정**: Event/Scope를 추가하면 반드시 **Reinstall to Workspace** 해야 반영됨. 안 하면 봇이 DM 이벤트 못 받음.

#### B-3. Google AI Studio API 키 발급
1. **https://aistudio.google.com/apikey** 접속, 구글 계정 로그인
2. **Create API key** → 새 프로젝트 또는 기존 프로젝트 선택 → 키 생성
3. 발급된 키 (`AIza...` 약 40자) 복사 → **`GOOGLE_API_KEY`** 또는 **`GOOGLE_API_KEYS`**

> 💡 **무료 한도가 빨리 닳을 것 같다면**: 다른 구글 계정으로 한 번 더 발급해서 두 키를 등록하면 자동 failover 동작. 같은 계정에서 여러 키 발급은 한도 공유라 의미 없음.

#### B-4. (Slack에서 봇 추가)
- 워크스페이스에서 좌측 사이드바 **Apps** 섹션 → 봇 검색 → 추가
- 봇과 1:1 DM 채널 열어두기

---

### C. 프로젝트 클론 + 환경 세팅

```bash
# 1) 클론
git clone <REPO_URL>
cd chat-bot

# 2) 가상환경 (venv)
python3.12 -m venv .venv
source .venv/bin/activate

# 3) 패키지 설치
pip install --upgrade pip
pip install -r requirements.txt
```

**4) `.env` 작성**
```bash
cp .env.example .env
# 그 후 에디터로 .env 열어서 토큰/키 채우기
```

`.env` 내용:
```
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...

# 단일 키
GOOGLE_API_KEY=AIza...
# 또는 여러 키(429 시 자동 failover):
# GOOGLE_API_KEYS=AIzaK1,AIzaK2

GEMINI_CHAT_MODEL=gemini-2.5-flash
GEMINI_EMBED_MODEL=gemini-embedding-001
GEMINI_EMBED_DIM=768

DB_PATH=./data/memos.db
```

> ⚠️ `.env` 는 절대 git에 push 안 됩니다 (`.gitignore` 에 박혀있음). 새 PC에선 본인이 직접 작성해야 합니다.

**5) macOS Homebrew Python SSL 이슈 사전 대비**
이미 `requirements.txt` 에 `certifi` 가 포함되고 `src/config.py` 가 `SSL_CERT_FILE` 을 자동 설정해서 처리됩니다. 따로 할 일 없음.

---

### D. 첫 실행

```bash
# 봇 실행
.venv/bin/python -m src.app
```

기대 출력:
```
[INFO] Bot 시작 | chat=gemini-2.5-flash | embed=gemini-embedding-001 (768d) | RAG threshold=0.55 | API keys=1
⚡ Bot 시작. Gemini API 키 1개. (종료: Ctrl+C)
[INFO] slack_bolt.adapter.socket_mode.builtin: Starting to receive messages from a new connection
```

Slack DM에서 봇에게 메시지:
- `hi` → 명령어 없음 → 의도 분류 → ask로 분류 → RAG 응답 (메모 없으면 "근거 없음")
- `저장: 테스트` → 메모 저장
- `목록` → 저장된 메모 표시

---

## 3. 학습 — 각 단계별 무엇을 왜 어떻게

### Step 0: 부트스트랩 (venv, .env, Slack App)
- **venv**: 프로젝트별 격리된 Python 환경. 시스템 Python 안 망가뜨림.
- **slack-bolt**: Slack 공식 Python 프레임워크. 이벤트 핸들러를 데코레이터로 등록.
- **Socket Mode**: Slack이 우리 PC로 WebSocket을 *역으로* 열어줌. 공개 URL 불필요. 개발용 표준.
- **`.env` + python-dotenv**: 토큰을 코드에서 분리. git에 노출 방지.

### Step 1: Echo Bot
**개념: Bolt 이벤트 핸들러 패턴**
```python
@app.event("message")
def handle(event, say):
    say("응답")
```
- `event`: Slack이 보낸 JSON (메시지 본문, 채널, 사용자 id 등)
- `say`: 들어온 채널에 답장하는 헬퍼

**필수 가드 2개**:
1. **봇 자기 메시지 무시** (`event.bot_id` 체크) — 안 하면 무한루프 → 한도 초과
2. **DM만 처리** (`channel_type == "im"`) — 채널에 초대했을 때 채널 메시지에 반응 안 함

### Step 2: SQLite CRUD + 명령 파서
**SQLite**: 별도 서버 없이 파일 하나가 DB. Python 표준 라이브러리.
**스키마**:
```sql
CREATE TABLE memos (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id         TEXT NOT NULL,
  content         TEXT NOT NULL,
  embedding_json  TEXT NOT NULL DEFAULT '',
  source_channel  TEXT,
  source_ts       TEXT,
  created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX idx_memos_src ON memos(source_channel, source_ts);
```
**멱등성(idempotency)**: `(source_channel, source_ts)` UNIQUE 제약 → Slack이 같은 이벤트를 재전송해도 중복 저장 안 됨. RAG 시스템에선 매우 중요한 패턴.

### Step 3: Gemini API 연결
**SDK 변천**:
- 옛날: `google-generativeai` (deprecated, 더 이상 업데이트 안 됨)
- **새것: `google-genai`** ← 이게 현재 표준 (이름이 한 글자 차이라 헷갈림)

**핵심 패턴**:
```python
from google import genai
from google.genai import types

client = genai.Client(api_key=KEY)
resp = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt,
    config=types.GenerateContentConfig(system_instruction=system),
)
print(resp.text)
```

**`system_instruction`** — 봇 페르소나/가드 문구를 모델에 박아두는 방식. 매 호출마다 적을 필요 없음.

**비용 인식**: 무료 250 RPD. 메시지 한 번 = 외부 API 한 번 호출 = **메모 내용이 Google 서버로 전송됨**.

### Step 4: 임베딩 + cosine top-k 검색 ⭐ 핵심

**임베딩이란**:
- `embed("회의")` → `[0.123, -0.45, 0.78, ...]` (768개 float)
- 의미가 비슷한 텍스트는 *벡터 공간에서 가까움*
- 단어 매칭이 아니라 **의미 매칭** 으로 검색 가능

**Cosine Similarity**:
- 공식: `cos(θ) = dot(a, b) / (||a|| × ||b||)`
- 결과 범위 -1 ~ 1, 1에 가까울수록 비슷
- numpy로 한 줄: `np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))`

**JSON 직렬화로 SQLite 저장**:
- 768개 float를 `json.dumps([0.123, ...])` 으로 TEXT 컬럼에 저장
- 메모 1개당 약 6KB → 수천 개까지 사실상 무문제
- 진짜 효율 필요해지면 BLOB + 바이너리 직렬화 (v2)

**Matryoshka 표현**:
- `gemini-embedding-001` 기본 3072차원이지만 앞쪽 768차원만 잘라써도 의미 유지하도록 학습됨
- `output_dimensionality=768` 명시 → 저장공간 1/4, cosine 계산 4배 빠름, 학습용 충분
- 자르는 모델에 따라 정규화가 망가질 수 있는데 cosine은 정규화 무관해서 안전

**임베딩 모델 일관성**:
- 저장할 때 쓴 모델 = 검색할 때 쓰는 모델 (둘 다 `gemini-embedding-001`)
- 모델이 다르면 차원이 같아도 *의미 공간이 달라* cosine 무의미
- 임베딩 모델/차원이 바뀌면 모든 메모를 다시 임베딩해야 함 → `scripts/backfill_embeddings.py`

**backfill 패턴**:
- 기존 데이터에 새 컬럼/특징 추가 시 채워넣는 작업
- 사내 RAG에서 문서 100만 건 초기 인덱싱이 바로 이 backfill의 큰 버전

### Step 5: RAG 답변 + 근거 표시 ⭐⭐ 본 게임

**RAG = Retrieval-Augmented Generation**:
1. **Retrieve**: 질문 임베딩 → top-k 메모 검색
2. **Augment**: 검색 결과를 프롬프트에 *직접 끼워넣음* (LLM은 DB 접근 못 함)
3. **Generate**: Gemini가 컨텍스트 기반으로 답변

**프롬프트 가드 — hallucination 방지**:
```
검색된 메모 안에 답의 근거가 없으면 절대 추측하지 말고
"저장된 메모에서 근거를 찾지 못했어요" 라고만 답해.
```
이 한 줄이 없으면 LLM이 일반 지식으로 답해버려서 *왜 메모를 검색했는지* 무의미해짐.

**임계치(threshold) 트레이드오프**:
- 낮은 임계치 (0.55): 누락 줄지만 무관 메모도 끌어옴 (노이즈)
- 높은 임계치 (0.7): 노이즈 줄지만 진짜 관련 메모도 누락
- 우리 케이스에선 **0.55** 가 적절 (HyDE 도입 후)

**근거 표시 (`📎 근거: #3, #5`)**:
- 사용자가 "이게 진짜 내 메모 기반인지" 확인 가능
- 사내 챗봇에선 *감사 추적 가능성* 위해 필수

### Step 6: 에러 처리 + 로그 + README
**시스템 경계(boundary) 에서만 try/except**:
- 내부 코드는 신뢰 → try/except 안 함
- 외부 API(Gemini)/외부 시스템(Slack)/DB는 항상 실패 가능 → catch 후 사용자에게 친절한 메시지

**친절한 에러 분류**:
- `503 ServerError` → "잠시 과부하예요"
- `429` → "무료 한도 초과, 내일 다시"
- `401/403` → "API 키 확인"

**진단 로깅**:
- 봇 시작 시 모델/임계치/키 개수
- RAG 호출 시 질문 / HyDE / 검색 점수 / 인용 id
- 로그만 보고 *왜 이 답이 나왔는지* 재구성 가능해야 함

### Step 7: 자동 의도 분류 (하이브리드)
**문제**: `저장:` 없이도 평서문은 메모, 의문문은 질문으로 자동 분기 원함.

**하이브리드 = 휴리스틱 + LLM fallback**:
1. **휴리스틱(어미/단서)** 으로 확신 가능하면 즉시 결정
   - 끝 `?` / 의문사(뭐/언제/어디/...) → ask
   - `~해야돼`, `~할게`, `~다`, `~예정` → save
2. **휴리스틱이 애매하면 LLM에게 위임** (한 단어 응답 SAVE/ASK)
3. **LLM도 실패하면 `ask` 로 fallback** (메모를 의도해도 질문으로 처리; 사용자가 "근거 없음" 응답 보고 명시적 `저장:` 재시도 가능)

**왜 ask로 fallback?**: save로 잘못 판단하면 사용자 모르게 메모가 쌓임. ask로 잘못 판단하면 사용자가 즉시 인지 가능. *덜 해로운 실수* 쪽으로 기울임.

**테스트 결과**: 12 케이스 중 11개 휴리스틱 정확, 1개 LLM fallback. 비용 효율 + 정확도 둘 다 확보.

### Step 8: HyDE — 검색 정확도 개선
**문제**: 짧고 추상적인 쿼리 ("내일 해야할일 리스트 좀") 는 cosine 점수가 낮아 임계치 미달.

**HyDE (Hypothetical Document Embeddings)**:
1. 쿼리 받음 → LLM에게 "이 질문에 대한 가상의 답변을 한 문단 작성" 요청
2. LLM이 "내일은 보고서 작성, 회의 자료 준비, 이메일 확인..." 같이 *답이 될 만한 텍스트* 생성
3. 이 **가상 답변을 임베딩** 해서 검색에 사용
4. 가상 답변은 실제 메모와 어휘/구조가 더 가까워 점수 향상

**왜 효과 있나**:
- 임베딩 모델은 *비슷한 구조/어휘* 의 텍스트 간 유사도를 잘 잡음
- 짧은 쿼리는 정보가 적어 매칭 실패
- 가상 답변은 답이 될 만한 *현실적 어휘* 를 포함해 메모와 가까워짐

**실측 결과** (사용자 케이스):
- 쿼리: "내일 해야할일 리스트 좀"
- 원래 쿼리 + 임계치 0.65: ❌ (점수 0.649, 간발의 차이로 미달)
- 원래 쿼리 + 임계치 0.55: ✅
- **HyDE + 임계치 0.55: ✅ (점수 0.661, 안전 마진 확보)**

**Ablation 인사이트**: 진짜 원인의 절반은 임계치, 나머지 절반은 HyDE. 두 기법을 *겹쳐* 사용하면 안정성 큼.

### Step 9 (보너스): API 키 failover
**문제**: 무료 250 RPD가 학습 중에 빨리 닳음.

**해결**: 여러 키 등록 → 429 발생 시 자동 다음 키로 전환.

**구현 핵심**:
```python
def _call_with_failover(fn):
    while True:
        try:
            return fn(_clients[_current_idx])
        except Exception as e:
            if _is_rate_limit(e):
                if _switch_to_next():
                    continue
                raise  # 모든 키 소진
            raise
```
- 호출 함수 추상화 → ask_llm/embed 모두 같은 패턴 재사용
- 상태(`_exhausted`)는 프로세스 메모리에만 → 봇 재시작 시 초기화 → 다음날 자동 회복

**주의**: 같은 Google 계정의 키 여러 개 = 한도 거의 공유. **다른 계정** 키여야 의미 있음.

---

## 4. 코드 구조 (파일별 역할)

```
chat-bot/
├── README.md              # 짧은 설치/사용 가이드
├── LEARNING.md            # ← 본 파일 (학습 + 환경 재현 통합)
├── .env.example           # 환경변수 템플릿 (git에 올라감)
├── .env                   # 실제 값 (gitignore)
├── .gitignore
├── requirements.txt
│
├── src/
│   ├── __init__.py
│   ├── app.py             # Slack Bolt 진입점. 이벤트 라우팅
│   ├── config.py          # .env 로드 + SSL_CERT_FILE 설정
│   ├── commands.py        # 명시적 명령어 파싱 (저장:, 목록, 삭제:)
│   ├── intent.py          # 자유 텍스트 의도 분류 (휴리스틱 + LLM fallback)
│   ├── memo_store.py      # SQLite CRUD (init, save, list_all, list_recent, delete)
│   ├── llm.py             # Gemini wrapper (ask_llm, embed) + 다중 키 failover
│   ├── search.py          # cosine top-k 검색
│   └── rag.py             # HyDE → 검색 → 컨텍스트 합성 → LLM → 근거 표시
│
├── scripts/
│   ├── __init__.py
│   ├── backfill_embeddings.py   # 임베딩 비어있는 메모 일괄 채우기
│   └── search_cli.py            # Slack 없이 검색 테스트
│
└── data/                  # SQLite DB 파일 위치 (gitignore)
```

### 각 파일의 책임 (한 줄씩)

| 파일 | 책임 |
|---|---|
| `src/app.py` | Slack 이벤트 받아서 적절한 핸들러로 라우팅, 시작 로그 |
| `src/config.py` | `.env` 읽고 검증, SSL 인증서 경로 설정 |
| `src/commands.py` | `저장:`, `목록`, `삭제:`, freeform 4종 파싱 |
| `src/intent.py` | freeform을 save/ask 로 자동 분류 |
| `src/memo_store.py` | SQLite 테이블 생성과 CRUD |
| `src/llm.py` | Gemini chat/embed 호출 + 다중 키 failover |
| `src/search.py` | numpy로 cosine top-k 계산 |
| `src/rag.py` | HyDE → 검색 → 프롬프트 합성 → LLM → 응답 객체 |

### 의존성 흐름
```
app.py
  ├─ commands.py
  ├─ intent.py      ─┐
  ├─ memo_store.py   │
  ├─ rag.py          │
  │    ├─ search.py  │
  │    │   └─ llm.py ─┘ (embed)
  │    └─ llm.py     (ask_llm, HyDE용)
  └─ llm.py          (embed for save)
```

순환 임포트 방지: `intent.py` 의 LLM 호출은 함수 안에서 lazy import.

---

## 5. 운영 노트

### 비용/한도 (Gemini 무료 티어)
질문 한 번 당 LLM 호출 수:

| 동작 | LLM 호출 | 임베딩 호출 |
|---|---|---|
| 명시적 명령 (`저장:`, `목록`, `삭제:`) | 0 | save면 1 |
| freeform → save (휴리스틱 OK) | 0 | 1 |
| freeform → save (휴리스틱 애매) | 1 (분류) | 1 |
| freeform → ask (휴리스틱 OK) | 2 (HyDE + 응답) | 1 |
| freeform → ask (휴리스틱 애매) | 3 (분류 + HyDE + 응답) | 1 |

무료 250 RPD = **하루 80~125 질문 가능**.

### 한도 리셋 시각
- 태평양 시간(PT) 자정 = **한국시간 오후 4시경**.
- 정확한 사용량: https://aistudio.google.com/apikey 에서 확인.

### 임계치 튜닝 위치
`src/rag.py`:
- `SCORE_THRESHOLD = 0.55` — 낮으면 누락 ↓ 노이즈 ↑
- `MAX_CONTEXT_MEMOS = 5` — 한 번에 LLM에 넘길 메모 수
- `SYSTEM_PROMPT` — 봇 페르소나/가드 문구
- `HYDE_PROMPT` — 가상 답변 생성 지시

### 보안
- `.env` 는 git에 절대 안 올라감 (`.gitignore` 에 박혀있음)
- API 키 노출 시: https://aistudio.google.com/apikey 에서 삭제 후 재발급
- Slack 토큰 노출 시: Slack App 설정 → Install App → Revoke + Reinstall

---

## 6. 실제로 막혔던 문제와 해결법

이 프로젝트 진행 중 실제로 만난 문제들과 해결.

### 6.1. Python 3.9 너무 낮음
- **증상**: macOS 기본 Python이 3.9.6 으로 너무 낮음
- **해결**: Homebrew로 `python@3.12` 설치
- **주의 (Apple Silicon)**: `/opt/homebrew` vs `/usr/local` 두 brew 충돌. `which brew` 가 잘못된 걸 가리키면 명시적으로 `/opt/homebrew/bin/brew install python@3.12`

### 6.2. SSL: CERTIFICATE_VERIFY_FAILED
- **증상**: Slack API 호출 시 SSL 인증 실패. Homebrew Python 흔한 이슈.
- **원인**: macOS 공식 Python은 설치 시 `Install Certificates.command` 가 CA 번들 연결해주지만, Homebrew Python엔 빠져있음.
- **해결**: `certifi` 설치 + `SSL_CERT_FILE` 환경변수를 `certifi.where()` 로 설정.
  - `src/config.py` 가 자동 설정함:
    ```python
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    ```

### 6.3. Slack 봇이 DM 받아도 무응답
- **원인 1**: `message.im` Bot Event 미구독.
- **원인 2**: Event/Scope 추가 후 **Reinstall to Workspace** 안 함. 가장 흔한 함정.
- **원인 3**: App Home의 "Allow users to send messages from messages tab" 미체크.
- **해결**: 위 3개 확인 + Slack 클라이언트 Cmd+R 새로고침.

### 6.4. Slack App 설정에 "Save Changes" 버튼 안 보임
- **원인**: 페이지 맨 아래 노란 띠(sticky)로 떠 있는데 스크롤 안 내려서 안 보이는 것.
- **해결**: 변경 후 페이지 끝까지 스크롤하면 우측 하단에 보임.

### 6.5. `google-generativeai` deprecation
- **증상**: `FutureWarning: All support for google.generativeai package has ended. Switch to google.genai`
- **해결**: 옛 SDK 제거 + 새 SDK 설치
  ```bash
  pip uninstall google-generativeai -y
  pip install google-genai
  ```
- **코드 변경**: 임포트와 API 호출 패턴이 다름.
  - 옛: `import google.generativeai as genai; model = genai.GenerativeModel(...)`
  - 새: `from google import genai; client = genai.Client(...); client.models.generate_content(...)`

### 6.6. `models/text-embedding-004 is not found`
- **원인**: 새 `google-genai` SDK에서 `text-embedding-004` 가 노출되지 않음.
- **해결**: `gemini-embedding-001` 사용. 기본 3072차원이지만 `output_dimensionality=768` 로 잘라써서 가볍게.
- **코드**:
  ```python
  client.models.embed_content(
      model="gemini-embedding-001",
      contents=text,
      config=types.EmbedContentConfig(output_dimensionality=768),
  )
  ```

### 6.7. RAG가 메모 못 봄 (Step 4 단계)
- **현상**: 메모 저장 후 질문하면 LLM이 "메모를 확인할 수 없다"고 답함.
- **원인**: Step 4까지는 *검색 기능을 만들었지만 챗 응답에 연결 안 한 상태*. 의도된 동작.
- **해결**: Step 5에서 `src/rag.py` 도입 후 자동 해결.

### 6.8. 503 Service Unavailable
- **원인**: Gemini 일시 과부하. 지역/시간대에 따라 가끔 발생.
- **해결**: 30초~1분 후 재시도. SDK가 tenacity로 자체 재시도 하지만 끝까지 안 풀리면 raise.

### 6.9. 짧고 추상적인 쿼리가 검색에 안 잡힘
- **현상**: "내일 해야할일 리스트 좀" → "근거 없음" 응답.
- **원인**: cosine 점수가 임계치(0.65) 미달.
- **해결**: HyDE 도입 + 임계치 0.55 완화. 두 가지 모두 기여.

### 6.10. 무료 한도 초과 (429)
- **원인**: 무료 250 RPD. v1.1에서 질문당 LLM 2~3회라 80~125 질문/일.
- **해결**:
  1. 다음날 오후 4시 이후 자동 회복
  2. **여러 Google 계정의 키 등록** → 자동 failover (이 봇이 지원)
  3. `gemini-2.5-flash-lite` 같은 한도 더 큰 모델로 임시 전환

### 6.11. 메모는 있는데 검색에 안 잡힘
- **원인**: `embedding_json` 컬럼이 빈 문자열 (Step 4 이전에 저장한 메모).
- **해결**: `python -m scripts.backfill_embeddings` 로 일괄 채움.
- **교훈**: 임베딩 모델/차원 바뀌면 동일하게 backfill 필요.

### 6.12. 사용자가 라벨을 거꾸로 보내는 토큰
- **상황**: `xoxb-` 와 `xapp-` 가 어느 게 BOT/APP 인지 헷갈림.
- **규칙**:
  - `xoxb-` = Bot User OAuth Token → `SLACK_BOT_TOKEN`
  - `xapp-` = App-Level Token → `SLACK_APP_TOKEN`
- **prefix 보고 매핑** 하면 됨.

---

## 7. v2 로드맵 (사내 챗봇으로 갈 때)

본 v1을 *참조 구현(reference implementation)* 으로 보고, 다음 변경이 필요합니다.

### 변경 필수 (보안/규모)
- ❗ **LLM 교체**: Gemini API → **Ollama 로컬** 또는 사내 LLM API. 외부 데이터 송출 금지.
  - `src/llm.py` 한 파일만 수정. `ask_llm/embed` 시그니처 그대로.
- ❗ **벡터DB 도입**: SQLite + 수동 cosine → **ChromaDB / pgvector / Qdrant**. 메모 수가 수만~수백만이 되면 전수 cosine은 느림.
  - `src/search.py` 만 교체. 검색 인터페이스 동일.

### 변경 권장 (운영)
- **데이터 소스 인덱싱**: Slack DM → Confluence/Notion/사내 DB/GitHub Wiki 크롤링 파이프라인
- **청킹(chunking)**: 긴 문서를 어떻게 자를지 (paragraph/sliding window/semantic)
- **증분 인덱싱**: 문서 갱신 감지 후 해당 벡터만 업데이트
- **권한 필터링**: 사용자별 접근 가능 문서만 검색
- **클라우드 배포**: Socket Mode → Events API HTTP. Railway/Fly.io/사내 K8s
- **모니터링/로깅**: Datadog/Grafana로 API 호출수/한도/검색 품질 추적
- **RAG 평가셋**: 정답 셋(query → 정답 문서) 구축 후 정확도 측정. 튜닝 근거.

### 학습용으로 *안* 한 것 (v2에서 고려)
- 의도 분류를 LLM 호출 1회로 통합 (FunctionCalling 패턴)
- 다국어 (메모는 한국어, 질문은 영어 등)
- 시간/날짜 인식 (메모에 "내일"을 절대 시각으로 변환)
- 멀티턴 대화 (이전 질문 컨텍스트 유지)
- 답변 스트리밍 (Slack streaming은 제한적)

### v1에서 검증한 *그대로 가져갈* 패턴
- ✅ `ask_llm/embed` 추상화 인터페이스
- ✅ 시스템 프롬프트 가드 (`근거 없으면 모른다고 답해`)
- ✅ 검색 → 컨텍스트 주입 → LLM → 근거 표시 흐름
- ✅ backfill 스크립트 패턴
- ✅ 친절한 에러 메시지 분류
- ✅ 휴리스틱 + LLM fallback 의도 분류
- ✅ HyDE 검색 개선
- ✅ 다중 API 키 failover

---

## 끝

v1을 끝까지 따라온 시점에서 **RAG 시스템의 모든 핵심 컴포넌트를 직접 짜본 상태** 입니다. 사내 챗봇 설계 회의에서 다른 사람들이 하는 말의 대부분이 이해 가능할 거예요.

문제 생기거나 v2 진행 시 본 문서의 관련 섹션을 다시 참고하시고, 새로운 발견이 있으면 본 문서에 계속 누적해두시는 걸 추천합니다 (개인 학습 노트로).
