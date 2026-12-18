

import sqlite3
import uuid
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().parent / "documents.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                pages INTEGER DEFAULT 0,
                status TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL DEFAULT 'New conversation',
                document_filename TEXT,
                document_context TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id) ON DELETE CASCADE
            )
        """)

        connection.commit()

    finally:
        connection.close()


def save_document_record(filename, pages):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO documents (filename, pages, status)
            VALUES (?, ?, ?)
            """,
            (filename, pages, "processed")
        )

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def create_conversation(title="New conversation"):
    conversation_id = str(uuid.uuid4())
    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO conversations (id, title)
            VALUES (?, ?)
            """,
            (conversation_id, title)
        )

        connection.commit()
        return conversation_id

    finally:
        connection.close()


def list_conversations():
    connection = get_connection()

    try:
        rows = connection.execute("""
            SELECT
                id,
                title,
                document_filename,
                created_at,
                updated_at
            FROM conversations
            ORDER BY updated_at DESC
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


def get_conversation(conversation_id):
    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM conversations
            WHERE id = ?
            """,
            (conversation_id,)
        ).fetchone()

        return dict(row) if row else None

    finally:
        connection.close()


def delete_conversation(conversation_id):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            DELETE FROM conversations
            WHERE id = ?
            """,
            (conversation_id,)
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


def get_messages(conversation_id):
    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT id, role, content, created_at
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (conversation_id,)
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


def add_message(conversation_id, role, content):
    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO messages (
                conversation_id,
                role,
                content
            )
            VALUES (?, ?, ?)
            """,
            (conversation_id, role, content)
        )

        if role == "user":
            conversation = connection.execute(
                """
                SELECT title
                FROM conversations
                WHERE id = ?
                """,
                (conversation_id,)
            ).fetchone()

            if conversation and conversation["title"] == "New conversation":
                title = content.strip().replace("\n", " ")[:60]

                connection.execute(
                    """
                    UPDATE conversations
                    SET title = ?
                    WHERE id = ?
                    """,
                    (title or "New conversation", conversation_id)
                )

        connection.execute(
            """
            UPDATE conversations
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (conversation_id,)
        )

        connection.commit()

    finally:
        connection.close()


def save_conversation_document(conversation_id, filename, context):
    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE conversations
            SET document_filename = ?,
                document_context = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (filename, context, conversation_id)
        )

        connection.commit()

    finally:
        connection.close()


def clear_conversation_document(conversation_id):
    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE conversations
            SET document_filename = NULL,
                document_context = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (conversation_id,)
        )

        connection.commit()

    finally:
        connection.close()
