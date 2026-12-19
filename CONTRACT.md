# AI 챗봇 서비스 공통 개발 계약 (CONTRACT.md)

이 문서는 Frontend(Codex)와 Backend(Claude) 간 **단일 진실 공급원(Single Source of Truth)**이다.
두 파트는 임의로 엔드포인트, 필드명, 에러 코드를 변경할 수 없으며, 수정이 필요할 경우 PR 본문에 제안하여 팀장 승인 후 반영한다.

## 1. 기본 규약

- **Backend**: Python 3.11+ / FastAPI / SQLite
- **Base URL**: `/api` (로컬 개발 시 예: `http://localhost:8000/api`)
- **Content-Type**: 모든 요청/응답은 `application/json; charset=utf-8`
- **인증 방식**: JWT Bearer Token
    - 로그인 후 발급받은 토큰을 요청 헤더에 포함: `Authorization: Bearer <access_token>`
    - 인증이 필요한 API에 토큰이 없거나 만료된 경우 `401 Unauthorized` 반환
- **시간 표기**: ISO 8601 UTC (`2026-12-19T08:00:00Z`)

## 2. 환경 변수 계약 (.env.example)

민감정보는 절대 코드나 문서에 하드코딩하지 않고 `.env`로 관리한다. (`.env`, `*.db`는 `.gitignore` 필수 등록)

```env
AI_API_KEY=your_ai_api_key_here
AI_MODEL=gemini-2.5-flash
AI_TIMEOUT_SECONDS=15
AI_CONTEXT_TURNS=5
DATABASE_URL=sqlite:///./app.db
JWT_SECRET_KEY=change_this_to_random_secret
JWT_EXPIRE_MINUTES=60
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,http://localhost:8000
```

## 3. DB 스키마 (SQLite)

### 3.1 `users` 테이블

| 컬럼            | 타입    | 제약조건                  | 설명                                   |
| :-------------- | :------ | :------------------------ | :------------------------------------- |
| `id`            | INTEGER | PRIMARY KEY AUTOINCREMENT | 사용자 고유 식별자                     |
| `username`      | TEXT    | NOT NULL, UNIQUE          | 로그인 아이디 (3~30자, 영문/숫자/밑줄) |
| `password_hash` | TEXT    | NOT NULL                  | 단방향 해시 비밀번호 (bcrypt 등)       |
| `created_at`    | TEXT    | NOT NULL                  | 가입 시각 (ISO 8601)                   |

### 3.2 `chat_logs` 테이블

| 컬럼         | 타입    | 제약조건                  | 설명                  |
| :----------- | :------ | :------------------------ | :-------------------- |
| `id`         | INTEGER | PRIMARY KEY AUTOINCREMENT | 대화 로그 고유 식별자 |
| `user_id`    | INTEGER | NOT NULL, FK (`users.id`) | 질문한 사용자 ID      |
| `question`   | TEXT    | NOT NULL                  | 사용자 질문 원문      |
| `answer`     | TEXT    | NOT NULL                  | AI 응답 원문          |
| `created_at` | TEXT    | NOT NULL                  | 생성 시각 (ISO 8601)  |

- 확인용 SQL 스크립트(`scripts/check_logs.sql`)는 최근 20건의 `chat_logs`를 `users.username`과 조인해 조회할 수 있도록 제공한다.

## 4. API 명세

### 4.1 헬스체크

- `GET /api/health` (인증 불필요)
- **Response `200 OK`**

```json
{ "status": "ok" }
```

### 4.2 회원가입

- `POST /api/auth/signup` (인증 불필요)
- **Request**

```json
{
    "username": "hong123",
    "password": "password1234"
}
```

- **검증 규칙**: `username` 3~30자 공백 불가, `password` 8자 이상
- **Response `201 Created`**

```json
{
    "user_id": 1,
    "username": "hong123",
    "created_at": "2026-12-19T08:00:00Z"
}
```

### 4.3 로그인

- `POST /api/auth/login` (인증 불필요)
- **Request**

```json
{
    "username": "hong123",
    "password": "password1234"
}
```

- **Response `200 OK`**

```json
{
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "user": {
        "user_id": 1,
        "username": "hong123"
    }
}
```

### 4.4 내 인증 상태 확인

- `GET /api/auth/me` (로그인 필수)
- 프론트엔드 초기 진입/새로고침 시 로그인 유지 여부 확인용
- **Response `200 OK`**

```json
{
    "user_id": 1,
    "username": "hong123"
}
```

### 4.5 챗봇 질문 및 응답

- `POST /api/chat` (로그인 필수)
- **Request**

```json
{
    "question": "내가 방금 뭘 물어봤지?"
}
```

- **백엔드 처리 계약**
    1. 입력 검증: 앞뒤 공백 제거 후 빈 문자열 불가, 최대 1,000자 제한
    2. 문맥 유지: DB에서 현재 사용자의 최근 `AI_CONTEXT_TURNS`(기본 5개) 대화를 시간순으로 불러와 AI 요청 컨텍스트에 포함
    3. AI 호출: 서버에서 `AI_TIMEOUT_SECONDS`(기본 15초) 타임아웃을 적용해 호출
    4. DB 저장: 성공한 질문/응답을 `chat_logs`에 저장
- **Response `200 OK`**

```json
{
    "chat_id": 42,
    "question": "내가 방금 뭘 물어봤지?",
    "answer": "직전에 '배포 방법'을 물어보셨고...",
    "created_at": "2026-12-19T08:05:12Z"
}
```

### 4.6 내 대화 로그 조회

- `GET /api/me/chats?limit=20&offset=0` (로그인 필수)
- **Response `200 OK`**

```json
{
    "total": 2,
    "items": [
        {
            "chat_id": 42,
            "question": "내가 방금 뭘 물어봤지?",
            "answer": "직전에 '배포 방법'을 물어보셨고...",
            "created_at": "2026-12-19T08:05:12Z"
        }
    ]
}
```

## 5. 표준 에러 응답 규격

모든 4xx / 5xx 오류는 아래 JSON 형식으로 반환하며, 프론트엔드는 `message`를 사용자에게 표시한다.

```json
{
    "error_code": "AI_TIMEOUT",
    "message": "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요."
}
```

| HTTP 상태 | `error_code`            | 발생 조건                                        |
| :-------- | :---------------------- | :----------------------------------------------- |
| `400`     | `INVALID_INPUT`         | 빈 질문, 1,000자 초과, 아이디/비밀번호 형식 오류 |
| `401`     | `UNAUTHORIZED`          | 미로그인, 만료/위조 토큰, 아이디·비밀번호 불일치 |
| `409`     | `USERNAME_EXISTS`       | 이미 가입된 `username`                           |
| `404`     | `NOT_FOUND`             | 존재하지 않는 API 경로 요청                      |
| `405`     | `METHOD_NOT_ALLOWED`    | 허용되지 않은 HTTP 메서드 요청                   |
| `504`     | `AI_TIMEOUT`            | AI API 응답 타임아웃 초과                        |
| `502`     | `AI_API_ERROR`          | AI API 네트워크 오류, 인증 오류, 외부 5xx 응답   |
| `500`     | `DB_SAVE_ERROR`         | 대화 로그 DB 저장 실패 (서비스는 중단되지 않음)  |
| `500`     | `INTERNAL_SERVER_ERROR` | 기타 예기치 않은 서버 오류                       |

## 6. 서버 로깅 규격 (Backend 필수)

모든 `/api/chat` 요청은 고유 `request_id`를 발급해 아래 4단계 이벤트를 반드시 로그로 남긴다.

```text
INFO  request_received user_id=1 path=/api/chat request_id=req_abc123
INFO  ai_call_start user_id=1 request_id=req_abc123 context_turns=3
INFO  ai_call_success request_id=req_abc123 latency_ms=1240
ERROR ai_call_fail request_id=req_abc123 error_code=AI_TIMEOUT detail="ReadTimeout"
INFO  db_save_success user_id=1 request_id=req_abc123 chat_id=42
ERROR db_save_fail user_id=1 request_id=req_abc123 detail="sqlite3.OperationalError"
```

## 7. 브랜치 및 PR 규칙

- `main`: 배포 완료된 안정 버전 (`develop`에서만 PR 머지)
- `develop`: 기능 통합 브랜치
- 작업 브랜치: `feat/be-<기능>`, `feat/fe-<기능>`, `fix/<이슈>`, `docs/<문서>`
- 커밋은 기능/검증 단위로 작게 나누어 팀원별 최소 10회 이상 유의미한 커밋을 유지한다.
- 모든 PR은 변경 파일 목록, 테스트 방법, 계약 변경 여부를 본문에 기재한다.
