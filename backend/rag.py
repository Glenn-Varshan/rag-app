import os
import json
import csv
import io
import fitz 
import re
import pypdf
from openai import OpenAI
from db import get_conn
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def clean_text(text):
    # Remove null bytes
    text = text.replace("\x00", "")
    # Normalize unicode whitespace
    text = text.encode("utf-8", "ignore").decode("utf-8")
    # Replace multiple newlines with a single newline
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Replace multiple spaces with a single space
    text = re.sub(r"[ \t]{2,}", " ", text)
    # Strip leading/trailing whitespace from each line
    lines = [line.strip() for line in text.splitlines()]
    # Remove empty duplicate lines
    seen_blank = False
    cleaned_lines = []
    for line in lines:
        if line == "":
            if not seen_blank:
                cleaned_lines.append(line)
            seen_blank = True
        else:
            seen_blank = False
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()

def extract_text(filename, file_bytes):
    ext = filename.rsplit(".", 1)[-1].lower()

    if ext in ("txt", "md"):
        text = file_bytes.decode("utf-8", errors="ignore")
        return clean_text(text)

    elif ext == "pdf":
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        pages = []
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text:
                # Remove hyphenated line breaks common in PDFs
                page_text = re.sub(r"-\n", "", page_text)
                # Join lines that are broken mid-sentence
                page_text = re.sub(r"(?<![.!?])\n(?![A-Z\n])", " ", page_text)
                pages.append(f"[Page {i+1}]\n{page_text}")
        return clean_text("\n\n".join(pages))

    elif ext == "csv":
        text = file_bytes.decode("utf-8", errors="ignore")
        reader = csv.DictReader(io.StringIO(text))
        rows = []
        for row in reader:
            # Format each row as "key: value, key: value" for better context
            row_text = ", ".join(f"{k.strip()}: {v.strip()}" for k, v in row.items() if v.strip())
            rows.append(row_text)
        return clean_text("\n".join(rows))

    elif ext == "json":
        data = json.loads(file_bytes.decode("utf-8", errors="ignore"))
        # Flatten nested JSON into readable key: value lines
        def flatten(obj, prefix=""):
            lines = []
            if isinstance(obj, dict):
                for k, v in obj.items():
                    lines.extend(flatten(v, f"{prefix}{k}: " if not prefix else f"{prefix} > {k}: "))
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    lines.extend(flatten(item, f"{prefix}[{i}] "))
            else:
                lines.append(f"{prefix}{obj}")
            return lines
        return clean_text("\n".join(flatten(data)))

    else:
        raise ValueError(f"Unsupported file type: .{ext}. Supported types are: txt, md, pdf, csv, json")

def chunk_text(text, chunk_size=500, overlap=50):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks

def embed(text):
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=text
    )
    return response.data[0].embedding

def ingest(title, text):
    chunks = chunk_text(text)
    conn = get_conn()
    cur = conn.cursor()
    for i, chunk in enumerate(chunks):
        embedding = embed(chunk)
        vector_str = "[" + ",".join(str(x) for x in embedding) + "]"
        cur.execute(
            "INSERT INTO documents (filename, chunk_index, content, embedding) VALUES (%s, %s, %s, %s::vector)",
            (title, i, chunk, vector_str)
        )
    conn.commit()
    cur.close()
    conn.close()
    return len(chunks)

def retrieve(query, top_k=4):
    query_embedding = embed(query)
    vector_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT content FROM documents
        ORDER BY embedding <-> %s::vector
        LIMIT %s
    """, (vector_str, top_k))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [row[0] for row in rows]

def answer(question):
    context_chunks = retrieve(question)
    context = "\n\n---\n\n".join(context_chunks)
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": f"Answer the user's question using only the context below. If you can't find the answer, say so.\n\nContext:\n{context}"}, #Prompt for the model
            {"role": "user", "content": question}
        ]
    )

    return response.choices[0].message.content, context_chunks