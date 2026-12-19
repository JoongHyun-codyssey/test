# Mori · AI 챗봇 서비스

로그인한 사용자가 이전 대화를 이어 가며 Claude에게 질문하고, 자신의 대화 기록을 다시 볼 수 있는 웹 챗봇입니다.

- **Frontend**: React 19 + Vite 6 (`frontend/`)
- **Backend**: Python 3.11+ / FastAPI / SQLite (`backend/`)
- **AI**: Anthropic Claude API (공식 Python SDK `anthropic`)
- **계약 문서**: [`CONTRACT.md`](CONTRACT.md). 엔드포인트, 필드명, 에러 코드, 로그 형식의 **단일 기준(Single Source of Truth)** 입니다. 이 README는 그 내용을 실제 코드에 맞춰 요약합니다.

## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [시스템 구조](#2-시스템-구조)
3. [API 명세](#3-api-명세)
4. [DB 구조](#4-db-구조)
5. [DB 및 로그 확인 가이드](#5-db-및-로그-확인-가이드)
6. [실행 및 배포 방법](#6-실행-및-배포-방법)
7. [팀 구성원 역할 및 작업 요약](#7-팀-구성원-역할-및-작업-요약)

---

## 1. 프로젝트 개요

### 문제 정의

단순한 AI 질문창은 다음 세 가지가 부족합니다.

- **문맥**: 앞에서 무엇을 물었는지 기억하지 못합니다.
- **기록**: 누가 무엇을 물었는지 남지 않습니다.
- **오류 안내**: AI가 느리거나 실패할 때 사용자가 무슨 일이 일어났는지 알 수 없습니다.

Mori는 계정별로 대화를 저장하고, 최근 대화를 문맥으로 함께 보내 질문을 이어 가게 합니다. 실패하면 원인별 오류 코드와 안내 문구를 돌려줍니다.

### 타겟 사용자

- 이전 질문을 기억하는 AI 대화가 필요한 개인 사용자
- 자신의 질문·답변 이력을 다시 확인하려는 사용자
- 서비스 운영 중 요청 단위 로그와 DB 기록으로 문제를 추적해야 하는 운영자·개발자

### 핵심 시나리오

| 단계 | 사용자 동작 | 시스템 동작 |
| :-- | :-- | :-- |
| ① 로그인 | `/signup`에서 가입 후 `/login`에서 로그인 | 비밀번호 bcrypt 해시 저장, JWT 발급. 프론트는 토큰을 `sessionStorage`에 저장하고, 새로고침 시 `GET /api/auth/me`로 로그인 상태를 복원 |
| ② 문맥 유지 질문/응답 | `/chat`에서 질문 전송 (예: "배포 방법 알려줘" → "내가 방금 뭘 물어봤지?") | 서버가 이 사용자의 최근 `AI_CONTEXT_TURNS`(기본 5)개 대화를 시간순으로 Claude에 함께 보내고, 성공한 질문/답변을 `chat_logs`에 저장 |
| ③ 오류 대응 | 빈 질문, 1,000자 초과, AI 지연·장애 상황 | 400 / 504 / 502 / 500을 `{error_code, message}`로 응답. 프론트는 `message`와 `error_code`를 표시하고 입력한 질문을 입력창에 복원 |
| ④ 내 로그 조회 | "대화 기록" 탭 | `GET /api/me/chats?limit=20&offset=0`으로 **본인 기록만** 최신순으로 20건씩 조회, 이전/다음 페이지 이동 |

---

## 2. 시스템 구조

### 아키텍처 흐름

```text
┌──────────────────────────┐   HTTP (JSON)              ┌──────────────────────────────┐
│  Browser                 │   Authorization: Bearer    │  FastAPI  (backend/app)      │
│  React + Vite (frontend) │ ─────────────────────────▶ │  /api/health, /api/auth/*    │
│  localhost:5173          │ ◀───────────────────────── │  /api/chat, /api/me/chats    │
└──────────────────────────┘  {error_code, message}     └───────┬──────────────┬───────┘
                                                                │              │
                                            최근 N개 대화 + 질문 │              │ 조회 / 저장
                                       (timeout=AI_TIMEOUT_SECONDS)             │
                                                                ▼              ▼
                                                    ┌──────────────────┐ ┌──────────────────┐
                                                    │  Claude API      │ │  SQLite          │
                                                    │  (anthropic SDK) │ │  users           │
                                                    └──────────────────┘ │  chat_logs       │
                                                                         └──────────────────┘
```

`POST /api/chat` 한 번의 처리 순서는 다음과 같습니다.

1. **인증**: `get_current_user`가 JWT를 검증합니다.
2. **입력 검증**: 질문의 앞뒤 공백을 제거하고 1~1,000자인지 확인합니다.
3. **문맥 조회**: 이 사용자의 최근 `AI_CONTEXT_TURNS`개 대화를 시간순으로 가져옵니다.
4. **Claude 호출**: `AI_TIMEOUT_SECONDS` 타임아웃으로 호출합니다. SDK 자동 재시도는 끕니다(`max_retries=0`).
5. **저장**: 성공한 질문/답변을 `chat_logs`에 저장합니다.
6. **응답**: 결과를 반환합니다.

요청마다 `request_id`(`req_` + 16진수 12자)를 발급합니다. 이 값은 4종 로그에 기록되고 응답 헤더 `X-Request-ID`로도 전달됩니다.

### 주요 컴포넌트

**Backend (`backend/app/`)**

| 경로 | 역할 |
| :-- | :-- |
| `main.py` | `create_app()`: CORS(`CORS_ORIGINS`), request_id 미들웨어, 에러 핸들러, 라우터 등록, 시작 시 `init_db()` |
| `config.py` | pydantic-settings로 환경 변수 로드 (레포 루트 `.env` → `backend/.env` 순, OS 환경 변수 우선) |
| `database.py` | SQLite 연결(`PRAGMA foreign_keys = ON`), `users`/`chat_logs` 테이블 생성 |
| `errors.py` | 모든 4xx/5xx를 `{error_code, message}`로 통일. 검증 오류는 422 대신 400 `INVALID_INPUT` |
| `security.py` | bcrypt 비밀번호 해시, JWT(HS256) 발급·검증 |
| `deps.py` | `get_current_user`: Bearer 토큰 검증 의존성 (실패 시 401) |
| `ai/claude_client.py` | Claude 호출, SDK 예외를 504 `AI_TIMEOUT` / 502 `AI_API_ERROR`로 변환 |
| `services/chat_service.py` | 최근 문맥 조회, 대화 저장, 내 대화 목록 조회 |
| `logging_config.py` | CONTRACT.md 6장 형식의 구조화 로그, request_id 생성 |
| `routers/` | `health.py`, `auth.py`, `chat.py`, `me.py` |
| `schemas/` | 요청/응답 모델과 입력 검증 (`auth.py`, `chat.py`) |

**Frontend (`frontend/src/`)**

| 경로 | 역할 |
| :-- | :-- |
| `api/client.js` | 공통 `fetch` 래퍼. `VITE_API_BASE_URL`, Bearer 헤더, 401 시 토큰 삭제 및 `unauthorized` 이벤트, 서버 `message`/`error_code` 보존 |
| `api/auth.js`, `api/chat.js` | signup/login/me, chat/me/chats API 호출 |
| `App.jsx` | 라우팅(`/login`, `/signup`, `/chat`)과 인증 상태 가드, 새로고침 시 세션 복원·재시도 |
| `AuthForm.jsx`, `validation.js` | 로그인/회원가입 폼과 클라이언트 측 입력 검증 (서버와 같은 아이디·비밀번호·질문 길이 규칙) |
| `ChatPage.jsx` | 채팅 / 대화 기록 탭, 사용자 이름, 로그아웃 |
| `chat/Conversation.jsx`, `chat/ChatMessages.jsx` | 질문 입력(Enter 전송, Shift+Enter 줄바꿈), 전송 중 잠금, 답변·오류 표시, 실패한 질문 복원 |
| `chat/ChatHistory.jsx` | 내 대화 기록 조회, 20건 단위 페이지 이동, 빈 목록·오류 재시도 |

**기타**

| 경로 | 역할 |
| :-- | :-- |
| `scripts/check_logs.sql` | `chat_logs` ⨝ `users` 최근 20건 확인용 SQL |
| `backend/tests/`, `frontend/test/` | pytest 76개, Node test runner 19개 (외부 API 호출은 모두 Mock) |

---

## 3. API 명세

- Base URL: `/api` (로컬 `http://localhost:8000/api`)
- 요청/응답 모두 `application/json; charset=utf-8`
- 🔒 표시는 `Authorization: Bearer <access_token>` 필요 (없거나 만료·위조 시 401 `UNAUTHORIZED`)
- 시각은 ISO 8601 UTC, 초 단위 (`2026-12-19T08:00:00Z`)
- 대화형 문서는 서버 실행 후 `http://localhost:8000/docs`에서 볼 수 있습니다

### 3.1 `GET /api/health`

```json
// 200 OK
{ "status": "ok" }
```

### 3.2 `POST /api/auth/signup`

- `username`: 영문·숫자·밑줄(`_`)만, 3~30자, 공백 불가
- `password`: 8자 이상

```json
// Request
{ "username": "hong123", "password": "password1234" }

// 201 Created
{ "user_id": 1, "username": "hong123", "created_at": "2026-12-19T08:00:00Z" }

// 409 Conflict (이미 가입된 username)
{ "error_code": "USERNAME_EXISTS", "message": "이미 사용 중인 아이디입니다." }

// 400 Bad Request (형식 오류)
{ "error_code": "INVALID_INPUT", "message": "아이디는 공백 없이 영문, 숫자, 밑줄(_)로 3~30자여야 합니다." }
```

### 3.3 `POST /api/auth/login`

```json
// Request
{ "username": "hong123", "password": "password1234" }

// 200 OK
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": { "user_id": 1, "username": "hong123" }
}

// 401 Unauthorized (없는 아이디, 비밀번호 불일치 모두 같은 응답)
{ "error_code": "UNAUTHORIZED", "message": "아이디 또는 비밀번호가 올바르지 않습니다." }
```

토큰 유효 시간은 `JWT_EXPIRE_MINUTES`(기본 60분)입니다.

### 3.4 `GET /api/auth/me` 🔒

```json
// 200 OK
{ "user_id": 1, "username": "hong123" }

// 401 Unauthorized
{ "error_code": "UNAUTHORIZED", "message": "로그인이 필요합니다." }
```

### 3.5 `POST /api/chat` 🔒

- `question`: 앞뒤 공백을 제거한 뒤 1~1,000자
- 최근 `AI_CONTEXT_TURNS`(기본 5)개 대화를 시간순으로 Claude에 함께 전달
- 성공한 질문/답변만 `chat_logs`에 저장

```json
// Request
{ "question": "내가 방금 뭘 물어봤지?" }

// 200 OK
{
  "chat_id": 42,
  "question": "내가 방금 뭘 물어봤지?",
  "answer": "배포 방법을 한 문장으로 알려달라고 물어봤습니다.",
  "created_at": "2026-12-19T08:05:12Z"
}

// 400 Bad Request
{ "error_code": "INVALID_INPUT", "message": "질문을 입력해 주세요." }
{ "error_code": "INVALID_INPUT", "message": "질문은 1,000자 이하로 입력해 주세요." }

// 504 Gateway Timeout (AI_TIMEOUT_SECONDS 초과)
{ "error_code": "AI_TIMEOUT", "message": "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요." }

// 502 Bad Gateway (AI 네트워크/인증/외부 5xx 오류, AI_API_KEY 미설정, 응답 거부·빈 응답)
{ "error_code": "AI_API_ERROR", "message": "AI 서비스와 통신 중 문제가 발생했어요. 잠시 후 다시 시도해 주세요." }

// 500 Internal Server Error (대화 저장 실패)
{ "error_code": "DB_SAVE_ERROR", "message": "대화 기록을 저장하지 못했어요. 잠시 후 다시 시도해 주세요." }
```

### 3.6 `GET /api/me/chats?limit=20&offset=0` 🔒

- 로그인한 사용자 **본인의** 대화만 최신순(`created_at DESC, id DESC`)으로 반환
- `limit` 1~100 (기본 20), `offset` 0 이상. 범위를 벗어나면 400 `INVALID_INPUT`
- `total`은 이 사용자의 전체 대화 수

```json
// 200 OK
{
  "total": 2,
  "items": [
    {
      "chat_id": 42,
      "question": "내가 방금 뭘 물어봤지?",
      "answer": "배포 방법을 한 문장으로 알려달라고 물어봤습니다.",
      "created_at": "2026-12-19T08:05:12Z"
    },
    {
      "chat_id": 41,
      "question": "배포 방법을 한 문장으로 알려줘",
      "answer": "배포 방법은 개발한 애플리케이션을 서버나 클라우드 환경에 업로드하여 ...",
      "created_at": "2026-12-19T08:04:58Z"
    }
  ]
}
```

### 3.7 표준 에러 응답

모든 4xx/5xx 응답은 아래 형식입니다. 프론트엔드는 `message`를 사용자에게 표시합니다.

```json
{ "error_code": "AI_TIMEOUT", "message": "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요." }
```

| HTTP | `error_code` | 발생 조건 |
| :-- | :-- | :-- |
| 400 | `INVALID_INPUT` | 빈 질문, 1,000자 초과, 아이디/비밀번호 형식 오류, 잘못된 JSON, `limit`/`offset` 범위 오류 |
| 401 | `UNAUTHORIZED` | 미로그인, 만료/위조 토큰, 아이디·비밀번호 불일치 |
| 404 | `NOT_FOUND` | 존재하지 않는 API 경로 요청 |
| 405 | `METHOD_NOT_ALLOWED` | 허용되지 않은 HTTP 메서드 요청 |
| 409 | `USERNAME_EXISTS` | 이미 가입된 `username` |
| 500 | `DB_SAVE_ERROR` | 대화 로그 DB 저장 실패 |
| 500 | `INTERNAL_SERVER_ERROR` | 기타 예기치 않은 서버 오류 |
| 502 | `AI_API_ERROR` | AI API 네트워크 오류, 인증 오류, 외부 5xx 응답 |
| 504 | `AI_TIMEOUT` | AI API 응답 타임아웃 초과 |

---

## 4. DB 구조

SQLite 파일은 `DATABASE_URL`(기본 `sqlite:///./app.db`)로 지정합니다. 서버를 시작할 때 테이블이 없으면 자동으로 만듭니다(`CREATE TABLE IF NOT EXISTS`). 외래 키는 연결마다 `PRAGMA foreign_keys = ON`으로 켭니다.

### `users`

| 컬럼 | 타입 | 제약조건 | 설명 |
| :-- | :-- | :-- | :-- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | 사용자 식별자 |
| `username` | TEXT | NOT NULL, UNIQUE | 로그인 아이디 (영문/숫자/밑줄 3~30자) |
| `password_hash` | TEXT | NOT NULL | bcrypt 해시 (평문 저장 안 함) |
| `created_at` | TEXT | NOT NULL | 가입 시각 (ISO 8601 UTC) |

### `chat_logs`

| 컬럼 | 타입 | 제약조건 | 설명 |
| :-- | :-- | :-- | :-- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | 대화 식별자 (API의 `chat_id`) |
| `user_id` | INTEGER | NOT NULL, FOREIGN KEY → `users.id` | 질문한 사용자 |
| `question` | TEXT | NOT NULL | 질문 (앞뒤 공백 제거 후) |
| `answer` | TEXT | NOT NULL | Claude 응답 |
| `created_at` | TEXT | NOT NULL | 생성 시각 (ISO 8601 UTC) |

인덱스: `idx_chat_logs_user_created ON chat_logs (user_id, created_at)`. 사용자별 최근 대화와 목록 조회에 쓰입니다.

### 관계

```text
users (1) ──────────< (N) chat_logs
  id  ◀──────────────────  user_id
```

한 사용자는 여러 대화를 가집니다. 모든 조회는 `user_id`로 한정하므로, 다른 사용자의 대화는 문맥에도 목록에도 섞이지 않습니다.

---

## 5. DB 및 로그 확인 가이드

### 5.1 API로 내 대화 확인

```bash
B=http://localhost:8000/api
TOKEN=$(curl -s -X POST $B/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"hong123","password":"password1234"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

curl -s "$B/me/chats?limit=20&offset=0" -H "Authorization: Bearer $TOKEN"
curl -s "$B/me/chats?limit=10&offset=10" -H "Authorization: Bearer $TOKEN"   # 다음 페이지
```

### 5.2 `scripts/check_logs.sql`로 DB 직접 확인

`chat_logs`와 `users`를 조인해 최근 20건을 조회합니다. 조회 컬럼은 `chat_id`, `username`, `question`, `answer`, `created_at`입니다.

```bash
# 레포 루트에서 (backend/ 에서 서버를 실행해 backend/app.db 가 생긴 경우)
sqlite3 -header -column backend/app.db < scripts/check_logs.sql
```

출력 예시:

```text
chat_id  username  question                                answer                                   created_at
-------  --------  --------------------------------------  ---------------------------------------  --------------------
2        hong123   내가 방금 뭘 물어봤지? 한 문장으로 답해줘  배포 방법을 한 문장으로 알려달라고 ...   2026-12-19T13:00:00Z
1        hong123   배포 방법을 한 문장으로 알려줘            배포 방법은 개발한 애플리케이션을 ...     2026-12-19T12:59:59Z
```

### 5.3 서버 로그 4종 이벤트 확인

`POST /api/chat` 요청마다 서버 표준 출력에 아래 이벤트가 같은 `request_id`로 남습니다(CONTRACT.md 6장). `detail`에는 짧은 실패 원인(예: `APITimeoutError`, `InternalServerError status=500`, `sqlite3.OperationalError`)만 기록하고, 질문·답변 본문이나 API 키는 로그에 남기지 않습니다.

| 순서 | 성공 | 실패 |
| :-- | :-- | :-- |
| 1 | `request_received user_id path request_id` | - |
| 2 | `ai_call_start user_id request_id context_turns` | - |
| 3 | `ai_call_success request_id latency_ms` | `ai_call_fail request_id error_code detail` (ERROR) |
| 4 | `db_save_success user_id request_id chat_id` | `db_save_fail user_id request_id detail` (ERROR) |

로그 예시 (성공 1건, 타임아웃 1건, 저장 실패 1건):

```text
INFO  request_received user_id=1 path=/api/chat request_id=req_879dfd6e3cc2
INFO  ai_call_start user_id=1 request_id=req_879dfd6e3cc2 context_turns=0
INFO  ai_call_success request_id=req_879dfd6e3cc2 latency_ms=1263
INFO  db_save_success user_id=1 request_id=req_879dfd6e3cc2 chat_id=1
ERROR ai_call_fail request_id=req_bfa86c2c34ce error_code=AI_TIMEOUT detail="APITimeoutError"
ERROR db_save_fail user_id=1 request_id=req_0c1d2e3f4a5b detail="sqlite3.OperationalError"
```

확인 방법은 다음과 같습니다.

```bash
# 1) 서버 로그를 파일로 남기며 실행
cd backend && uvicorn app.main:app --port 8000 2>&1 | tee server.log

# 2) 응답 헤더의 X-Request-ID 확인
curl -s -D - -o /dev/null -X POST localhost:8000/api/chat \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"안녕"}' | grep -i x-request-id

# 3) 해당 요청의 4종 이벤트만 보기
grep req_879dfd6e3cc2 server.log
grep -E 'ai_call_fail|db_save_fail' server.log   # 실패만 보기
```

---

## 6. 실행 및 배포 방법

### 6.1 요구 사항

- Python 3.11 이상 (3.13, 3.14에서 테스트 통과 확인)
- Node.js 20 / npm 10 (Node 20.17, npm 10.8에서 확인)
- SQLite 3 CLI (`scripts/check_logs.sql` 실행용, 선택)
- Anthropic API 키 (실제 AI 답변용. 없으면 `/api/chat`은 502)

### 6.2 로컬 실행 — Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env
# .env 에서 AI_API_KEY 와 JWT_SECRET_KEY 를 실제 값으로 바꾼다
#   JWT_SECRET_KEY 생성 예: python -c "import secrets; print(secrets.token_urlsafe(48))"

uvicorn app.main:app --reload --port 8000
pytest -q          # 76 passed (Claude 호출은 Mock, 실제 키 불필요)
```

### 6.3 로컬 실행 — Frontend

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173 (strictPort: 5173 고정, 백엔드 CORS 허용 목록과 일치)
npm test           # 19 passed (네트워크 Mock)
```

API 주소를 바꾸려면 `frontend/.env.example`을 `frontend/.env.local`로 복사한 뒤 `VITE_API_BASE_URL`을 수정하고 Vite를 다시 시작합니다. 값에는 `/api`까지 포함합니다.

### 6.4 프로덕션 빌드 / 배포 절차

레포에는 Dockerfile이나 CI/CD 같은 배포 자동화 설정이 아직 없습니다. 아래는 현재 코드 기준의 수동 배포 절차입니다.

1. **Backend 서버 준비**
   ```bash
   cd backend
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt          # 운영에는 테스트 의존성 불필요
   ```
2. **운영용 환경 변수 설정** (`backend/.env` 또는 서버 환경 변수)
   - `AI_API_KEY`: 운영용 키
   - `JWT_SECRET_KEY`: 새 랜덤 값
   - `CORS_ORIGINS`: 실제 프론트엔드 도메인 (예: `https://chat.example.com`)
   - `DATABASE_URL`: 영속 디스크 경로 (예: `sqlite:////var/lib/mori/app.db`)
3. **Backend 실행**: `--reload` 없이 실행합니다. 앞단에 HTTPS 리버스 프록시(nginx 등)를 둡니다.
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
4. **Frontend 빌드**: API 주소는 빌드 시점에 결정되므로 먼저 지정합니다.
   ```bash
   cd frontend
   npm ci
   VITE_API_BASE_URL=https://api.example.com/api npm run build   # 결과물: frontend/dist/
   ```
5. **정적 파일 배포**: `frontend/dist/`를 웹 서버에 올립니다. `/login`, `/signup`, `/chat` 직접 접근에도 `index.html`을 돌려주도록 SPA fallback을 설정합니다(예: nginx `try_files $uri /index.html;`).
6. **확인**: `GET /api/health` → `{"status":"ok"}`, 로그인 → 질문 → 대화 기록 순서로 동작을 확인합니다.

### 6.5 환경 변수

**Backend**: `backend/.env.example` (CONTRACT.md 2장과 같은 키)

| 키 | 기본값 | 설명 |
| :-- | :-- | :-- |
| `AI_API_KEY` | (빈 값) | Anthropic API 키. **민감정보** |
| `AI_MODEL` | `claude-haiku-4-5` | Claude 모델 ID |
| `AI_TIMEOUT_SECONDS` | `15` | Claude 호출 타임아웃(초). 초과 시 504 |
| `AI_CONTEXT_TURNS` | `5` | 문맥으로 보낼 최근 대화 수 (0~50) |
| `DATABASE_URL` | `sqlite:///./app.db` | SQLite 경로 (상대 경로는 서버 실행 위치 기준) |
| `JWT_SECRET_KEY` | (필수, 기본값 없음) | JWT 서명 키. **민감정보**. 없으면 서버가 시작되지 않음 |
| `JWT_EXPIRE_MINUTES` | `60` | 토큰 유효 시간(분) |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173,http://localhost:8000` | 허용 Origin (쉼표 구분) |

코드에는 `.env.example`에 없는 선택 키도 두 개 있습니다. `AI_MAX_TOKENS`(기본 2048)와 `JWT_ALGORITHM`(기본 `HS256`)입니다.

**Frontend**: `frontend/.env.example`

| 키 | 기본값 | 설명 |
| :-- | :-- | :-- |
| `VITE_API_BASE_URL` | `http://localhost:8000/api` | 백엔드 API 주소. 브라우저에 그대로 노출되므로 비밀값을 넣지 않음 |

루트의 `.env.sample`에는 `AI_MODEL`만 있습니다. 실제 설정은 위 두 `.env.example`을 복사해서 사용합니다.

### 6.6 민감정보 관리

- 실제 키와 시크릿은 `.env` 파일에만 두고, 코드·문서·커밋·PR 본문에는 절대 적지 않습니다. 예시 파일(`.env.example`)에는 자리표시 값만 둡니다.
- `.gitignore`가 세 군데에서 적용됩니다.

| 파일 | 제외 대상 |
| :-- | :-- |
| `.gitignore` (루트) | `.env`, `*.db`, `__pycache__/`, `node_modules/`, `frontend/dist/` |
| `backend/.gitignore` | `.venv/`, `.pytest_cache/`, `*.db`, `.env`, `__pycache__/` |
| `frontend/.gitignore` | `.env`, `.env.*` (단 `!.env.example`은 포함), `*.local` |

- 커밋 전에 `git status`로 `.env`나 `*.db`가 목록에 없는지 확인합니다. `git check-ignore -v backend/.env`로 무시 규칙이 적용되는지 확인할 수 있습니다.
- 키가 노출되었다면 즉시 Anthropic Console에서 폐기하고 새로 발급합니다.

---

## 7. 팀 구성원 역할 및 작업 요약

CONTRACT.md 서문에 따라 **Frontend는 Codex, Backend는 Claude**가 맡고, **Tech Lead**가 계약 관리와 PR 검수·통합을 맡았습니다. 레포의 모든 커밋은 하나의 GitHub 계정(`JoongHyun-codyssey`)으로 기록되어 있습니다. 그래서 역할은 작업 브랜치(`feat/be-*`, `feat/fe-*`)와 커밋 접두사(`(be)`, `(fe)`)로 구분됩니다.

| 역할 | 담당 | 브랜치 / PR | 커밋 |
| :-- | :-- | :-- | :-- |
| Tech Lead | 팀장 | `CONTRACT.md` 관리, PR #1~#4 검수·머지 | 머지 커밋 4개 |
| Backend | Claude | `feat/be-auth` (PR #1), `feat/be-chat-pipeline` (PR #2) | `(be)`·`(scripts)` 16개 + `develop` 문서 반영 3개 |
| Frontend | Codex | `feat/fe-auth` (PR #3), `feat/fe-chat-ui` (PR #4) | `(fe)` 22개 |

### Tech Lead (PR 검수·통합)

- CONTRACT.md(API, DB 스키마, 에러 코드, 로그 형식, 브랜치 규칙)를 작성하고, `main` / `develop` / `feat/*` 브랜치 전략을 정했습니다.
- PR #1~#4를 리뷰하고 `develop`에 머지했습니다.
- **리뷰 반영 요청**: PR #1에서 테스트 의존성 수정과 새 가상환경 재검증을 요청했습니다(`aaedc32`).
- **계약 변경 승인**
  - 에러 코드 `NOT_FOUND`(404), `METHOD_NOT_ALLOWED`(405) 추가 (PR #1)
  - `AI_MODEL` 예시를 Claude 모델로 변경 (PR #2)
- 승인된 계약 변경을 CONTRACT.md 5장·2장에 직접 반영했습니다. `develop` 커밋(`e3f207b`, `d104fdd`)은 Tech Lead 요청으로 Backend가 올렸습니다.

### Backend (Claude)

- **PR #1 `feat/be-auth`** (8 커밋)
  - FastAPI 구조, .env 설정, CORS, 표준 에러 응답, `GET /api/health`
  - SQLite `users` / `chat_logs` 초기화
  - signup(bcrypt, 409) / login(JWT, 401) / me(JWT 의존성)
  - pytest
- **PR #2 `feat/be-chat-pipeline`** (8 커밋)
  - Claude API 클라이언트: 타임아웃 504 / 오류 502 매핑
  - 최근 문맥 조회와 대화 저장 서비스
  - CONTRACT.md 6장 구조화 로깅과 request_id
  - `POST /api/chat`, `GET /api/me/chats`
  - `scripts/check_logs.sql`
  - pytest 76개 (Claude 호출은 Mock)
- **`develop` 직접 커밋** (Tech Lead 요청)
  - `CONTRACT.md`, `.gitignore`, `.env.sample` 추가 (`e3f207b`)
  - `.gitignore` 패턴 수정 (`6b8ab7c`)
  - CONTRACT.md 2장 `AI_MODEL` 반영 (`d104fdd`)

### Frontend (Codex)

- **PR #3 `feat/fe-auth`** (12 커밋)
  - React + Vite 환경
  - API 공통 클라이언트: Bearer 헤더, 401 처리
  - 로그인/회원가입 폼과 입력 검증
  - 세션 복원·재시도, 인증 상태별 라우팅
  - 반응형 인증 화면과 Mori 일러스트
  - 토큰 없는 로그인 실패 회귀 수정
- **PR #4 `feat/fe-chat-ui`** (10 커밋)
  - 질문 전송·대화 기록 API
  - 질문 길이 검증 (유니코드 경계)
  - 전송 잠금, 답변·UTC 시각·대기·오류 표시, 실패한 질문 복원
  - 대화 기록 페이지 조회
  - 채팅·기록 탭 화면
  - 400·502·504 오류 테스트

### 작업 흐름 요약

```text
8eb2e55 first commit
  └─ PR #1 feat/be-auth          → develop (f7a5846)
  └─ CONTRACT.md · .gitignore 반영 (e3f207b, 6b8ab7c)
  └─ PR #2 feat/be-chat-pipeline → develop (2c55c46)
  └─ PR #3 feat/fe-auth          → develop (8221383)
  └─ PR #4 feat/fe-chat-ui       → develop (ebec4c3)
  └─ CONTRACT.md 2장 AI_MODEL 반영 (d104fdd)
```
