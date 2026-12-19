-- 최근 대화 로그 20건 확인용 (CONTRACT.md 3.2)
-- 사용법 (레포 루트에서, 서버를 backend/ 에서 실행했다면):
--   sqlite3 -header -column backend/app.db < scripts/check_logs.sql
SELECT
    c.id         AS chat_id,
    u.username   AS username,
    c.question   AS question,
    c.answer     AS answer,
    c.created_at AS created_at
FROM chat_logs AS c
JOIN users AS u ON u.id = c.user_id
ORDER BY c.created_at DESC, c.id DESC
LIMIT 20;
