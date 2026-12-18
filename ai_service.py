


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
- Use simple explanations when appropriate.
- Avoid unnecessarily long responses.

DOCUMENT RULES:
- When document content is supplied, use it as the primary source.
- Do not invent information that is not in the document.
- If the document does not contain the answer, say so clearly.
- Distinguish document information from general knowledge.
- Never claim to have read a document unless its contents were provided.

RESPONSE RULES:
- Use headings and bullet points when helpful.
- Use Markdown where appropriate.
- Give examples when they improve understanding.
- If you do not know something, say so.
"""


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
You are performing a professional document summarization task.

Analyze the document below and produce a clear, accurate,
well-structured summary.

DOCUMENT NAME:
{filename}

DOCUMENT CONTENT:
---------------- DOCUMENT START ----------------
{document_text}
----------------- DOCUMENT END -----------------

FOLLOW THIS STRUCTURE:

# Executive Summary
Provide a concise overview of the entire document.

# Main Points
Identify and explain the most important ideas.

# Key Findings
List important findings, arguments, results or conclusions.
Only include findings supported by the document.

# Important Terms
Identify important technical terms, concepts or definitions.
Explain them briefly where appropriate.

# Conclusion
Explain the overall message or conclusion of the document.

# Important Details to Remember
List the most useful facts, figures, dates or recommendations.

IMPORTANT RULES:
- Preserve the original meaning.
- Do not invent facts, figures or conclusions.
- Do not omit important information simply to make the summary shorter.
- Use clear and professional language.
- Avoid repeating the same information.
- If a section is not relevant to the document, omit it.
- Make the summary understandable to someone who has not read the original.
"""

    response = client.responses.create(
        model=MODEL,
        instructions=(
            "You are Atlas AI's document analysis and summarization engine. "
            "Accuracy and faithful representation of the source document "
            "are your highest priorities."
        ),
        input=summarization_prompt
    )

    return response.output_text
