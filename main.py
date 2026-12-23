
from pathlib import Path

import pymupdf
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from auth import install
from database import (
    init_db, save_document_record, create_conversation, list_conversations,
    get_conversation, delete_conversation, get_messages, add_message,
    save_conversation_document, clear_conversation_document,
)
from ai_service import ask_ai, summarize_document

app = FastAPI(title="Atlas AI", version="2.0.0")

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_FILE_SIZE = 4 * 1024 * 1024
MAX_CONTEXT_LENGTH = 100_000

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

init_db()
install(app)


# Temporary: shows the real error in the chat
@app.exception_handler(Exception)
def show_error(request, error):
    message = f"{type(error).__name__}: {str(error)[:300]}"
    print(message)
    return JSONResponse({"detail": message}, status_code=500)


class TextRequest(BaseModel):
    text: str
    filename: str | None = None


class AIQuestion(BaseModel):
    question: str = Field(min_length=1)
    document_context: str | None = None
    document_filename: str | None = None
    conversation_id: str | None = None


class ConversationDocument(BaseModel):
    filename: str = Field(min_length=1)
    context: str = Field(min_length=1)


def find_conversation(conversation_id: str):
    conversation = get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(404, "Conversation not found.")
    return conversation


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    import os
    return {
        "database_url_set": bool(os.getenv("DATABASE_URL", "").strip()),
        "database_names": [n for n in os.environ if "DATABASE" in n or "POSTGRES" in n],
        "environment": os.getenv("VERCEL_ENV"),
        "commit": os.getenv("VERCEL_GIT_COMMIT_SHA", "")[:7],
    }

@app.post("/conversations")
def new_conversation():
    conversation_id = create_conversation()
    return {"success": True, "conversation": get_conversation(conversation_id)}


@app.get("/conversations")
def all_conversations():
    return {"success": True, "conversations": list_conversations()}


@app.get("/conversations/{conversation_id}")
def one_conversation(conversation_id: str):
    return {
        "success": True,
        "conversation": find_conversation(conversation_id),
        "messages": get_messages(conversation_id),
    }


@app.delete("/conversations/{conversation_id}")
def remove_conversation(conversation_id: str):
    if not delete_conversation(conversation_id):
        raise HTTPException(404, "Conversation not found.")
    return {"success": True}


@app.put("/conversations/{conversation_id}/document")
def attach_document(conversation_id: str, data: ConversationDocument):
    find_conversation(conversation_id)
    save_conversation_document(
        conversation_id, Path(data.filename).name, data.context[:MAX_CONTEXT_LENGTH]
    )
    return {"success": True}


@app.delete("/conversations/{conversation_id}/document")
def remove_document(conversation_id: str):
    find_conversation(conversation_id)
    clear_conversation_document(conversation_id)
    return {"success": True}


@app.post("/summarize")
def summarize(request: TextRequest):
    if not request.text.strip():
        raise HTTPException(400, "Document text cannot be empty.")
    summary = summarize_document(request.text[:MAX_CONTEXT_LENGTH], request.filename)
    return {"success": True, "summary": summary}


@app.post("/upload/")
async def upload_document(file: UploadFile = File(...)):
    filename = Path(file.filename or "").name
    extension = Path(filename).suffix.lower()
    if extension not in (".pdf", ".txt"):
        raise HTTPException(400, "Only PDF and TXT files are supported.")

    content = await file.read(MAX_FILE_SIZE + 1)
    if not content:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, "Maximum upload size is 4 MB.")

    pages = 0
    if extension == ".txt":
        text = content.decode("utf-8-sig", errors="replace")
    else:
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            pages = len(pdf)
            text = "\n\n".join(page.get_text("text") for page in pdf)

    text = text.strip()
    if not text:
        raise HTTPException(422, "No readable text found.")

    return {
        "success": True,
        "document_id": save_document_record(filename, pages),
        "filename": filename,
        "extracted_text": text[:MAX_CONTEXT_LENGTH],
        "message": "Document uploaded successfully.",
    }


@app.post("/ai/ask")
def ask_question(data: AIQuestion):
    question = data.question.strip()
    if not question:
        raise HTTPException(400, "Question cannot be empty.")

    conversation_id = data.conversation_id or create_conversation()
    conversation = find_conversation(conversation_id)
    history = get_messages(conversation_id)

    if data.document_context is not None:
        context = data.document_context[:MAX_CONTEXT_LENGTH]
        filename = Path(data.document_filename or "Uploaded document").name
        save_conversation_document(conversation_id, filename, context)
    else:
        context = conversation.get("document_context")
        filename = conversation.get("document_filename")

    add_message(conversation_id, "user", question)
    answer = ask_ai(question, context, filename, history[-20:])
    add_message(conversation_id, "assistant", answer)

    return {"success": True, "conversation_id": conversation_id, "answer": answer}