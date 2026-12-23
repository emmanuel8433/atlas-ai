
import json
import os
import urllib.request

from fastapi.responses import JSONResponse

from database import DATABASE_URL, current_user, get_connection

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()

PUBLIC = {"/", "/config", "/health", "/about", "/favicon.ico"}
BLOCKED = ("/documents", "/save-document", "/database")


def get_user_id(token):
    request = urllib.request.Request(
        f"{SUPABASE_URL}/auth/v1/user",
        headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)["id"]
    except Exception:
        return None


def prepare_tables():
    connection = get_connection()
    try:
        try:
            connection.execute("ALTER TABLE conversations ADD COLUMN user_id TEXT")
            connection.commit()
        except Exception:
            connection.rollback()  # column already exists

        if DATABASE_URL:  # block direct public access to your tables
            for table in ("documents", "conversations", "messages"):
                connection.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            connection.commit()
    finally:
        connection.close()


def install(app):
    prepare_tables()

    @app.get("/config")
    def config():
        return {"url": SUPABASE_URL, "key": SUPABASE_KEY}

    @app.middleware("http")
    async def require_login(request, call_next):
        path = request.url.path
        if path in PUBLIC or path.startswith("/static/"):
            return await call_next(request)
        if path.startswith(BLOCKED):
            return JSONResponse({"detail": "Not found."}, status_code=404)

        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        user_id = get_user_id(token) if token else None
        if not user_id:
            return JSONResponse({"detail": "Please log in."}, status_code=401)

        current_user.set(user_id)
        return await call_next(request)