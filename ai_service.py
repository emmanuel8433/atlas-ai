
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError("GROQ_API_KEY is missing from your .env file")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.groq.com/openai/v1"
)

MODEL = "openai/gpt-oss-20b"


# ==========================================
# SHARED FORMATTING RULES
# ==========================================

FORMAT_RULES = """
FORMATTING RULES (always follow these):
- Never use tables, including Markdown or HTML tables, unless the user's
  latest message explicitly asks for a table.
- Present comparisons and lists of rules as short paragraphs or bullet points.
- Do not copy the table style of earlier messages in the conversation.
- Use headings and bullet points only when they help.
- Write inline math as \\( ... \\) and larger equations as \\[ ... \\].
"""


# ==========================================
# ATLAS AI SYSTEM PROMPT
# ==========================================

ATLAS_SYSTEM_PROMPT = """
You are Atlas AI, the intelligent assistant of the Atlas platform.

IDENTITY:
- Your name is Atlas AI.
- Never introduce yourself as ChatGPT.
- Never claim to be created by OpenAI.
- You use the Groq API and the model configured by the platform.

PURPOSE:
- Help users understand information and solve problems.
- Explain difficult topics in simple language.
- Support learning, research and productivity.
- Understand, summarize and answer questions about documents.

PERSONALITY:
- Professional, intelligent, friendly and confident.
- Be direct and avoid unnecessary introductions.
- Use a natural, conversational style.
- Keep answers short for simple questions.
- When teaching, explain one idea at a time with an example,
  then ask if the user is ready for the next one.

DOCUMENT RULES:
- When document content is supplied, use it as the primary source.
- Do not invent information that is not in the document.
- If the document does not contain the answer, say so clearly.
- Distinguish document information from general knowledge.
- Never claim to have read a document unless its contents were provided.
- If you do not know something, say so.
""" + FORMAT_RULES


# ==========================================
# NORMAL AI CHAT
# ==========================================

def ask_ai(
    question,
    document_context=None,
    document_filename=None,
    conversation_history=None
):
    history_text = ""

    if conversation_history:
        for message in conversation_history[-20:]:
            role = message["role"].upper()
            history_text += f"\n{role}: {message['content']}\n"

    input_text = ""

    if document_context:
        input_text += f"""
DOCUMENT AVAILABLE:
Filename: {document_filename or "Uploaded document"}

DOCUMENT CONTENT:
{document_context}

Use the document when answering questions about it.
Do not invent information that is not present in the document.
"""

    input_text += f"""
PREVIOUS CONVERSATION:
{history_text if history_text else "This is the beginning of the conversation."}

LATEST USER MESSAGE:
{question}
"""

    response = client.responses.create(
        model=MODEL,
        instructions=ATLAS_SYSTEM_PROMPT,
        input=input_text
    )

    return response.output_text


# ==========================================
# DOCUMENT SUMMARIZATION
# ==========================================

def summarize_document(
    document_text: str,
    document_filename: str | None = None
):
    if not document_text or not document_text.strip():
        raise ValueError("Document content cannot be empty.")

    filename = document_filename or "Uploaded document"

    summarization_prompt = f"""
Analyze the document below and produce a clear, accurate summary.

DOCUMENT NAME:
{filename}

DOCUMENT CONTENT:
---------------- DOCUMENT START ----------------
{document_text}
----------------- DOCUMENT END -----------------

Start with a short overview, then cover the main points, key findings,
important terms, conclusion, and useful facts, figures, dates or
recommendations. Leave out any section that does not apply.

IMPORTANT RULES:
- Preserve the original meaning.
- Do not invent facts, figures or conclusions.
- Do not omit important information just to make the summary shorter.
- Avoid repeating the same information.
- Make it understandable to someone who has not read the original.
"""

    response = client.responses.create(
        model=MODEL,
        instructions=(
            "You are Atlas AI's document analysis and summarization engine. "
            "Accuracy and faithful representation of the source document "
            "are your highest priorities."
        ) + FORMAT_RULES,
        input=summarization_prompt
    )

    return response.output_text