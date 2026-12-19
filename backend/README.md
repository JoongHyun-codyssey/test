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
│   ├── schemas/auth.py  # 요청/응답 모델, 입력 검증
│   └── routers/         # health.py, auth.py
└── tests/               # pytest
```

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
```
