from app.database import init_db


def _columns(db, table):
    return {r["name"]: r for r in db.execute(f"PRAGMA table_info({table})")}


def test_users_table_schema(db):
    cols = _columns(db, "users")
    assert set(cols) == {"id", "username", "password_hash", "created_at"}
    assert cols["id"]["pk"] == 1
    for name in ("username", "password_hash", "created_at"):
        assert cols[name]["type"] == "TEXT" and cols[name]["notnull"] == 1
    unique = [i for i in db.execute("PRAGMA index_list(users)") if i["unique"]]
    unique_cols = {db.execute(f"PRAGMA index_info({i['name']})").fetchone()["name"] for i in unique}
    assert "username" in unique_cols


def test_chat_logs_table_schema(db):
    cols = _columns(db, "chat_logs")
    assert set(cols) == {"id", "user_id", "question", "answer", "created_at"}
    assert cols["user_id"]["type"] == "INTEGER" and cols["user_id"]["notnull"] == 1
    fks = db.execute("PRAGMA foreign_key_list(chat_logs)").fetchall()
    assert [(fk["table"], fk["from"], fk["to"]) for fk in fks] == [("users", "user_id", "id")]


def test_init_db_is_idempotent(db_path, client):
    init_db(str(db_path))
    init_db(str(db_path))
