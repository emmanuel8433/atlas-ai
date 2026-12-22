

import json
import sqlite3
from pathlib import Path

import pymupdf
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from database import (
    get_connection,
    init_db,
    save_document_record,
    create_conversation,
    list_conversations,
    get_conversation,
    delete_conversation,
    get_messages,
    add_message,
    save_conversation_document,
    clear_conversation_document,
)

from ai_service import ask_ai, summarize_document


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

app = FastAPI(
    title="Atlas AI",
    description="An intelligent assistant for document understanding and productivity.",
    version="2.0.0"
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DOCUMENTS_JSON = BASE_DIR / "documents.json"

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_CONTEXT_LENGTH = 100_000
MAX_HISTORY_MESSAGES = 20

if not STATIC_DIR.is_dir():
    raise RuntimeError(f"Static directory not found: {STATIC_DIR}")

app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static"
)

init_db()


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class TextRequest(BaseModel):
    text: str
    filename: str | None = None


class DocumentCreate(BaseModel):
    filename: str = Field(min_length=1)
    pages: int = Field(default=0, ge=0)
    status: str = "pending"


class DocumentUpdate(BaseModel):
    filename: str = Field(min_length=1)
    pages: int = Field(ge=0)
    status: str = Field(min_length=1)


class AIQuestion(BaseModel):
    question: str = Field(min_length=1)
    document_context: str | None = None
    document_filename: str | None = None
    conversation_id: str | None = None


class ConversationDocument(BaseModel):
    filename: str = Field(min_length=1)
    context: str = Field(min_length=1)


# --------------------------------------------------
# HOME AND INFORMATION ROUTES
# --------------------------------------------------

@app.get("/")
def home():
    index_file = STATIC_DIR / "index.html"

    if not index_file.is_file():
        raise HTTPException(
            status_code=404,
            detail="Frontend index.html was not found."
        )

    return FileResponse(index_file)


@app.get("/about")
def about():
    return {
        "name": "Atlas AI",
        "version": "2.0.0",
        "purpose": (
            "An intelligent assistant for document understanding "
            "and productivity."
        )
    }


@app.get("/health")
def health():
    return {
        "success": True,
        "status": "operational",
        "application": "Atlas AI"
    }


@app.get("/document/{filename}")
def get_document(filename: str):
    return {
        "filename": Path(filename).name,
        "message": "Document information received."
    }


# --------------------------------------------------
# CONVERSATION MANAGEMENT
# --------------------------------------------------

@app.post("/conversations")
def create_new_conversation():
    try:
        conversation_id = create_conversation()

        conversation = get_conversation(conversation_id)

        return {
            "success": True,
            "conversation": conversation
        }

    except sqlite3.Error as error:
        print(f"Conversation creation error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not create a conversation."
        )


@app.get("/conversations")
def get_all_conversations():
    try:
        return {
            "success": True,
            "conversations": list_conversations()
        }

    except sqlite3.Error as error:
        print(f"Conversation retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve conversations."
        )


@app.get("/conversations/{conversation_id}")
def retrieve_conversation(conversation_id: str):
    try:
        conversation = get_conversation(conversation_id)

        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        messages = get_messages(conversation_id)

        return {
            "success": True,
            "conversation": conversation,
            "messages": messages
        }

    except HTTPException:
        raise

    except sqlite3.Error as error:
        print(f"Conversation retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not open this conversation."
        )


@app.delete("/conversations/{conversation_id}")
def remove_conversation(conversation_id: str):
    try:
        deleted = delete_conversation(conversation_id)

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        return {
            "success": True,
            "message": "Conversation deleted successfully."
        }

    except HTTPException:
        raise

    except sqlite3.Error as error:
        print(f"Conversation deletion error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not delete this conversation."
        )


@app.put("/conversations/{conversation_id}/document")
def attach_document_to_conversation(
    conversation_id: str,
    data: ConversationDocument
):
    try:
        conversation = get_conversation(conversation_id)

        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        save_conversation_document(
            conversation_id,
            Path(data.filename).name,
            data.context[:MAX_CONTEXT_LENGTH]
        )

        return {
            "success": True,
            "message": "Document attached to conversation."
        }

    except HTTPException:
        raise

    except sqlite3.Error as error:
        print(f"Document attachment error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not attach document to conversation."
        )


@app.delete("/conversations/{conversation_id}/document")
def remove_document_from_conversation(conversation_id: str):
    try:
        conversation = get_conversation(conversation_id)

        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        clear_conversation_document(conversation_id)

        return {
            "success": True,
            "message": "Document removed from conversation."
        }

    except HTTPException:
        raise

    except sqlite3.Error as error:
        print(f"Document removal error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not remove document from conversation."
        )


# --------------------------------------------------
# AI SUMMARIZATION
# --------------------------------------------------

@app.post("/summarize")
def summarize_text(request: TextRequest):
    if not request.text.strip():
        raise HTTPException(
            status_code=400,
            detail="Document text cannot be empty."
        )

    try:
        summary = summarize_document(
            document_text=request.text,
            document_filename=request.filename
        )

        return {
            "success": True,
            "summary": summary,
            "filename": request.filename
        }

    except Exception as error:
        print(f"Document summarization error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not summarize this document."
        )


# --------------------------------------------------
# DOCUMENT UPLOAD AND TEXT EXTRACTION
# --------------------------------------------------

@app.post("/upload/")
async def upload_document(file: UploadFile = File(...)):
    try:
        if not file.filename:
            raise HTTPException(
                status_code=400,
                detail="No filename provided."
            )

        filename = Path(file.filename).name
        extension = Path(filename).suffix.lower()

        if extension not in (".pdf", ".txt"):
            raise HTTPException(
                status_code=400,
                detail="Only PDF and TXT files are supported."
            )

        content = await file.read(MAX_FILE_SIZE + 1)

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File is too large. Maximum upload size is 10 MB."
            )

        pages = 0

        if extension == ".txt":
            try:
                extracted_text = content.decode("utf-8-sig")

            except UnicodeDecodeError:
                raise HTTPException(
                    status_code=400,
                    detail="Could not decode this text file. Use UTF-8 encoding."
                )

        else:
            pdf = None

            try:
                pdf = pymupdf.open(
                    stream=content,
                    filetype="pdf"
                )

                if pdf.is_encrypted:
                    raise HTTPException(
                        status_code=400,
                        detail="Password-protected PDFs are not supported."
                    )

                pages = len(pdf)

                extracted_text = "\n\n".join(
                    page.get_text("text")
                    for page in pdf
                )

            except HTTPException:
                raise

            except Exception as error:
                print(f"PDF extraction error: {error}")

                raise HTTPException(
                    status_code=400,
                    detail="Unable to read this PDF document."
                )

            finally:
                if pdf is not None:
                    pdf.close()

        extracted_text = extracted_text.strip()

        if not extracted_text:
            raise HTTPException(
                status_code=422,
                detail=(
                    "No readable text was found. "
                    "This may be a scanned PDF."
                )
            )

        truncated = len(extracted_text) > MAX_CONTEXT_LENGTH
        extracted_text = extracted_text[:MAX_CONTEXT_LENGTH]

        try:
            document_id = save_document_record(
                filename,
                pages
            )

        except sqlite3.Error as error:
            print(f"Database save error: {error}")

            raise HTTPException(
                status_code=500,
                detail="The document was processed, but its database record could not be saved."
            )

        return {
            "success": True,
            "document_id": document_id,
            "filename": filename,
            "file_type": extension[1:].upper(),
            "total_pages": pages,
            "extracted_text": extracted_text,
            "truncated": truncated,
            "message": "Document uploaded and processed successfully."
        }

    finally:
        await file.close()


# --------------------------------------------------
# JSON DOCUMENT STORAGE
# --------------------------------------------------

@app.get("/documents")
def get_documents():
    if not DOCUMENTS_JSON.exists():
        return {"documents": []}

    try:
        with open(DOCUMENTS_JSON, "r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise ValueError("Invalid documents JSON structure.")

        data.setdefault("documents", [])

        return data

    except (json.JSONDecodeError, ValueError):
        raise HTTPException(
            status_code=500,
            detail="The documents JSON file contains invalid data."
        )


@app.post("/save-document")
def save_document(document: dict):
    try:
        if DOCUMENTS_JSON.exists():
            with open(DOCUMENTS_JSON, "r", encoding="utf-8") as file:
                data = json.load(file)
        else:
            data = {"documents": []}

        if not isinstance(data, dict):
            raise ValueError("Invalid documents JSON structure.")

        data.setdefault("documents", [])
        data["documents"].append(document)

        with open(DOCUMENTS_JSON, "w", encoding="utf-8") as file:
            json.dump(
                data,
                file,
                indent=4,
                ensure_ascii=False
            )

        return {
            "success": True,
            "message": "Document information saved successfully.",
            "document": document
        }

    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"JSON storage error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not save document information."
        )


# --------------------------------------------------
# DATABASE DOCUMENT MANAGEMENT
# --------------------------------------------------

@app.post("/database/documents")
def save_document_to_database(document: DocumentCreate):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO documents (filename, pages, status)
            VALUES (?, ?, ?)
            """,
            (
                document.filename,
                document.pages,
                document.status
            )
        )

        connection.commit()

        return {
            "success": True,
            "message": "Document saved successfully.",
            "document_id": cursor.lastrowid,
            "filename": document.filename
        }

    except sqlite3.Error as error:
        print(f"Database error: {error}")

        raise HTTPException(
            status_code=500,
            detail="A database error occurred."
        )

    finally:
        if connection:
            connection.close()


@app.get("/database/documents")
def get_documents_from_database():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM documents ORDER BY id DESC"
        )

        rows = cursor.fetchall()

        return {
            "success": True,
            "documents": [
                {
                    "id": row[0],
                    "filename": row[1],
                    "pages": row[2],
                    "status": row[3],
                    "created_at": row[4]
                }
                for row in rows
            ]
        }

    except sqlite3.Error as error:
        print(f"Database retrieval error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve documents from the database."
        )

    finally:
        if connection:
            connection.close()


@app.put("/database/documents/{document_id}")
def update_document(
    document_id: int,
    document: DocumentUpdate
):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE documents
            SET filename = ?, pages = ?, status = ?
            WHERE id = ?
            """,
            (
                document.filename,
                document.pages,
                document.status,
                document_id
            )
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        connection.commit()

        return {
            "success": True,
            "message": "Document updated successfully.",
            "document_id": document_id
        }

    except HTTPException:
        raise

    except sqlite3.Error as error:
        print(f"Database update error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not update document."
        )

    finally:
        if connection:
            connection.close()


@app.delete("/database/documents/{document_id}")
def delete_document(document_id: int):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM documents WHERE id = ?",
            (document_id,)
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        connection.commit()

        return {
            "success": True,
            "message": "Document deleted successfully.",
            "document_id": document_id
        }

    except HTTPException:
        raise

    except sqlite3.Error as error:
        print(f"Database deletion error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Could not delete document."
        )

    finally:
        if connection:
            connection.close()


# --------------------------------------------------
# AI QUESTION ANSWERING WITH CONVERSATION MEMORY
# --------------------------------------------------

@app.post("/ai/ask")
def ask_question(data: AIQuestion):

    question = data.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:
        # Reuse an existing conversation or create a new one.
        conversation_id = data.conversation_id

        if conversation_id:
            conversation = get_conversation(conversation_id)

            if not conversation:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found."
                )
        else:
            conversation_id = create_conversation()
            conversation = get_conversation(conversation_id)

        # Load previous messages BEFORE saving the latest question.
        previous_messages = get_messages(conversation_id)

        # Use newly supplied document context when available.
        # Otherwise, restore the document attached to this conversation.
        if data.document_context is not None:
            document_context = data.document_context[:MAX_CONTEXT_LENGTH]
            document_filename = (
                Path(data.document_filename).name
                if data.document_filename
                else "Uploaded document"
            )

            save_conversation_document(
                conversation_id,
                document_filename,
                document_context
            )

        else:
            document_context = conversation.get("document_context")
            document_filename = conversation.get("document_filename")

        # Save the user's latest message.
        add_message(
            conversation_id,
            "user",
            question
        )

        # Ask the AI using the previous conversation history.
        answer = ask_ai(
            question=question,
            document_context=document_context,
            document_filename=document_filename,
            conversation_history=previous_messages[-MAX_HISTORY_MESSAGES:]
        )

        # Save the AI response.
               # Save the AI response.
        add_message(
            conversation_id,
            "assistant",
            answer
        )

        return {
            "success": True,
            "conversation_id": conversation_id,
            "question": question,
            "answer": answer
        }

    except HTTPException:
        raise

    except Exception as error:
        print(f"AI question error: {error}")

        raise HTTPException(
            status_code=500,
            detail=(
                "The AI request failed. Check your API configuration "
                "and try again."
            )
        )
    except HTTPException:
        raise

    except Exception as error:
        print(f"AI question error: {error}")

        raise HTTPException(
            status_code=500,
            detail=(
                "The AI request failed. Check your API configuration "
                "and try again."
            )
        )
