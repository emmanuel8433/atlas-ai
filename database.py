
import sqlite3
from pathlib import Path

# Database location
DATABASE_PATH = Path(__file__).resolve().parent / "documents.db"


# Connect to the database
def get_connection():
    return sqlite3.connect(DATABASE_PATH, timeout=10)


# Create the documents table
def init_db():

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                pages INTEGER DEFAULT 0,
                status TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()

    except sqlite3.Error as error:

        if connection is not None:
            connection.rollback()

        raise RuntimeError(
            "Could not initialize the database."
        ) from error

    finally:
        if connection is not None:
            connection.close()