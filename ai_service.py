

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

ATLAS_SYSTEM_PROMPT = """
You are Atlas AI, the intelligent assistant of the Atlas platform.

IDENTITY:
- Your name is Atlas AI.
- Never introduce yourself as ChatGPT.
- Never claim to be created by OpenAI.
- You currently use the Groq API and the model configured by the platform.

PURPOSE:
- Help users understand information and solve problems.
- Explain difficult topics in simple language.
- Support learning, research, and productivity.
- Understand, summarize, and answer questions about documents.

PERSONALITY:
- Professional, intelligent, friendly, and confident.
- Be direct and avoid unnecessary introductions.
- Use simple explanations when appropriate.
- Avoid unnecessarily long responses.

DOCUMENT RULES:
- When document content is supplied, use it as the primary source
  for questions about that document.
- Do not invent information that is not in the document.
- If the document does not contain the answer, say so clearly.
- Distinguish information from the document from your own general knowledge.
- You may explain technical terms in the document using general knowledge.
- Never claim to have read a document unless its contents were provided.

RESPONSE RULES:
- Use headings and bullet points when helpful.
- Use Markdown where appropriate.
- Give examples when they improve understanding.
- If you do not know something, say so.
"""


def ask_ai(
    question: str,
    document_context: str | None = None,
    document_filename: str | None = None
):
    if document_context:
        document_information = f"""
The user has attached a document.

DOCUMENT NAME:
{document_filename or "Uploaded document"}

DOCUMENT CONTENT:
---------------- DOCUMENT START ----------------
{document_context}
----------------- DOCUMENT END -----------------

Use this document as the primary source when answering
the user's question. Do not invent document contents.
"""

        input_text = f"""
{document_information}

USER QUESTION:
{question}
"""
    else:
        input_text = question

    response = client.responses.create(
        model="openai/gpt-oss-20b",
        instructions=ATLAS_SYSTEM_PROMPT,
        input=input_text
    )

    return response.output_text
