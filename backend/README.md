# Backend (FastAPI)

API 명세, DB 스키마, 에러 규격은 레포 루트 [`CONTRACT.md`](../CONTRACT.md)를 따른다.

## 구조

```
backend/
├── app/
│   ├── main.py          # create_app(), CORS, 라우터 등록, lifespan(init_db)
│   ├── config.py        # .env 기반 설정 (pydantic-settings)
│   ├── database.py      # SQLite 연결, users / chat_logs 스키마 초기화
│   ├── errors.py        # {error_code, message} 표준 에러 핸들러
│   ├── security.py      # bcrypt 해시, JWT 발급/검증
│   ├── deps.py          # get_current_user (JWT Bearer 인증 의존성)
│   ├── logging_config.py # CONTRACT.md 6장 구조화 로그, request_id
│   ├── ai/claude_client.py      # Claude API 호출 (anthropic SDK, 타임아웃/오류 매핑)
│   ├── services/chat_service.py # 최근 문맥 조회, 대화 저장, 내 대화 목록
│   ├── schemas/         # auth.py, chat.py (요청/응답 모델, 입력 검증)
│   └── routers/         # health.py, auth.py, chat.py, me.py
└── tests/               # pytest (Claude 호출은 모두 Mock)

../scripts/check_logs.sql  # 최근 대화 로그 20건 확인용 SQL
```

## AI 설정 (.env)

| 변수 | 기본값 | 설명 |
| :-- | :-- | :-- |
| `AI_API_KEY` | (없음) | Anthropic API 키. 비어 있으면 `/api/chat` 은 502 `AI_API_ERROR` |
| `AI_MODEL` | `claude-haiku-4-5` | Claude 모델 ID |
| `AI_TIMEOUT_SECONDS` | `15` | Claude 호출 타임아웃(초). 초과 시 504 `AI_TIMEOUT` (SDK 자동 재시도 없음) |
| `AI_CONTEXT_TURNS` | `5` | 문맥으로 함께 보낼 최근 대화 수 |

## 로컬 실행

Python 3.11+ 필요.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env
# .env 의 JWT_SECRET_KEY 를 랜덤 값으로 교체:
#   python -c "import secrets; print(secrets.token_urlsafe(48))"

uvicorn app.main:app --reload --port 8000
```

- `.env`는 레포 루트 `.env` → `backend/.env` 순서로 읽으며, 같은 키는 뒤의 값과 OS 환경 변수가 우선한다.
- `DATABASE_URL=sqlite:///./app.db`의 상대 경로는 서버를 실행한 디렉터리 기준이다 (`backend/`에서 실행 권장).
- 테이블은 서버 시작 시 자동 생성된다 (`CREATE TABLE IF NOT EXISTS`).
- API 문서: http://localhost:8000/docs

## 테스트

```bash
cd backend
pytest -q
```

테스트는 매번 임시 SQLite 파일과 테스트용 JWT 키를 사용하므로 로컬 `.env`/`app.db`에 영향을 주지 않는다.

## curl 예시

```bash
curl -s localhost:8000/api/health

curl -s -X POST localhost:8000/api/auth/signup \
  -H 'Content-Type: application/json' \
  -d '{"username":"hong123","password":"password1234"}'

TOKEN=$(curl -s -X POST localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"hong123","password":"password1234"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

curl -s localhost:8000/api/auth/me -H "Authorization: Bearer $TOKEN"

curl -s -X POST localhost:8000/api/chat \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"배포 방법 알려줘"}'

curl -s "localhost:8000/api/me/chats?limit=20&offset=0" -H "Authorization: Bearer $TOKEN"
```

## 로그 / DB 확인

서버 표준 출력에 CONTRACT.md 6장 형식의 로그가 남는다.

```text
INFO  request_received user_id=1 path=/api/chat request_id=req_3f9a1c2b7d4e
INFO  ai_call_start user_id=1 request_id=req_3f9a1c2b7d4e context_turns=0
INFO  ai_call_success request_id=req_3f9a1c2b7d4e latency_ms=1240
INFO  db_save_success user_id=1 request_id=req_3f9a1c2b7d4e chat_id=1
```

응답 헤더 `X-Request-ID` 로 같은 요청의 로그를 찾을 수 있다.

```bash
# 레포 루트에서
sqlite3 -header -column backend/app.db < scripts/check_logs.sql
```
