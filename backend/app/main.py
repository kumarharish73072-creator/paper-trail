import json
import logging
import re
import uuid
from contextlib import asynccontextmanager

import chromadb
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pypdf import PdfReader

from .config import CHUNK_OVERLAP, CHUNK_SIZE, DATA_DIR, MAX_UPLOAD_MB, PROVIDER, TOP_K
from .db import connect, init_db, now
from .providers import answer_question, embed_texts

vector_client = chromadb.PersistentClient(path=str(DATA_DIR / "chroma"))
logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI PDF Intelligence Assistant", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"], allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


def _chunks(text: str) -> list[str]:
    words = text.split()
    if not words:
        return []
    size = max(100, CHUNK_SIZE)
    overlap = min(max(0, CHUNK_OVERLAP), size - 1)
    result, start = [], 0
    while start < len(words):
        end = min(len(words), start + size)
        result.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap
    return result


def _collection(doc_id: str):
    return vector_client.get_or_create_collection(name=f"doc_{doc_id}", metadata={"hnsw:space": "cosine"})


@app.get("/api/health")
def health():
    return {"status": "ok", "provider": PROVIDER}


@app.get("/api/documents")
def list_documents():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
    return [dict(row) for row in rows]


@app.post("/api/documents", status_code=201)
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a PDF file.")
    raw = await file.read(MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"PDF exceeds the {MAX_UPLOAD_MB} MB limit.")
    try:
        import io
        reader = PdfReader(io.BytesIO(raw))
        page_chunks = []
        for page_number, page in enumerate(reader.pages, start=1):
            text = re.sub(r"\s+", " ", page.extract_text() or "").strip()
            for part in _chunks(text):
                page_chunks.append({"text": part, "page": page_number})
    except Exception as exc:
        raise HTTPException(400, f"Could not read this PDF: {exc}") from exc
    if not page_chunks:
        raise HTTPException(422, "No selectable text found. Scanned PDFs need OCR before upload.")

    doc_id = str(uuid.uuid4())
    try:
        for start in range(0, len(page_chunks), 64):
            batch = page_chunks[start:start + 64]
            vectors = embed_texts([chunk["text"] for chunk in batch])
            _collection(doc_id).add(
                ids=[f"chunk_{start + i}" for i in range(len(batch))],
                documents=[chunk["text"] for chunk in batch],
                embeddings=vectors,
                metadatas=[{"page": chunk["page"], "name": file.filename} for chunk in batch],
            )
        doc = {"id": doc_id, "name": file.filename, "page_count": len(reader.pages),
               "chunk_count": len(page_chunks), "created_at": now()}
        with connect() as conn:
            conn.execute("INSERT INTO documents VALUES (?, ?, ?, ?, ?)", tuple(doc.values()))
        return doc
    except Exception as exc:
        logger.exception("PDF indexing failed for %r", file.filename)
        try:
            vector_client.delete_collection(f"doc_{doc_id}")
        except Exception:
            pass
        raise HTTPException(502, "Indexing failed. Check your provider key and server logs, then try again.") from exc


@app.get("/api/documents/{doc_id}/messages")
def get_messages(doc_id: str):
    with connect() as conn:
        exists = conn.execute("SELECT 1 FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not exists:
            raise HTTPException(404, "Document not found.")
        rows = conn.execute("SELECT * FROM messages WHERE document_id=? ORDER BY id", (doc_id,)).fetchall()
    return [{**dict(row), "sources": json.loads(row["sources"])} for row in rows]


@app.post("/api/documents/{doc_id}/chat")
def chat(doc_id: str, body: AskRequest):
    question = body.question.strip()
    if not question:
        raise HTTPException(400, "Question cannot be blank.")
    with connect() as conn:
        doc = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not doc:
            raise HTTPException(404, "Document not found.")
        history_rows = conn.execute("SELECT role, content FROM messages WHERE document_id=? ORDER BY id", (doc_id,)).fetchall()
    try:
        vector = embed_texts([question])[0]
        matches = _collection(doc_id).query(query_embeddings=[vector], n_results=min(TOP_K, doc["chunk_count"]))
        passages = []
        for i, content in enumerate(matches["documents"][0]):
            meta = matches["metadatas"][0][i]
            passages.append({"text": content, "page": meta["page"], "name": meta["name"]})
        answer = answer_question(question, passages, [dict(row) for row in history_rows])
        with connect() as conn:
            conn.execute("INSERT INTO messages(document_id, role, content, sources, created_at) VALUES (?, 'user', ?, '[]', ?)", (doc_id, question, now()))
            conn.execute("INSERT INTO messages(document_id, role, content, sources, created_at) VALUES (?, 'assistant', ?, ?, ?)", (doc_id, answer, json.dumps(passages), now()))
        return {"answer": answer, "sources": passages}
    except Exception as exc:
        logger.exception("Chat request failed for document %s", doc_id)
        raise HTTPException(502, "Could not answer this question. Check your provider configuration and server logs.") from exc


@app.delete("/api/documents/{doc_id}", status_code=204)
def delete_document(doc_id: str):
    with connect() as conn:
        result = conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
        conn.execute("DELETE FROM messages WHERE document_id=?", (doc_id,))
        if result.rowcount == 0:
            raise HTTPException(404, "Document not found.")
    try:
        vector_client.delete_collection(f"doc_{doc_id}")
    except Exception:
        pass
