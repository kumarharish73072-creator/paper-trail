# AI PDF Intelligence Assistant

Ask questions about your PDFs. The app extracts text, splits it into page-aware chunks, embeds them into Chroma, retrieves relevant passages, and answers with page citations. Chat history is saved per document in SQLite.

## Requirements

- Python 3.11+
- Node.js 20+
- An OpenAI or Gemini API key

## Run locally

1. Start the API:

   ```bash
   cd backend
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   cp .env.example .env
   # Edit .env and set OPENAI_API_KEY or GEMINI_API_KEY
   uvicorn app.main:app
   ```

2. Start the UI in another terminal:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

Open http://localhost:5173. The API runs at http://localhost:8000 and its interactive docs are at `/docs`. Run without auto-reload while testing uploads so the server does not restart while Chroma writes its local index under `backend/data/`. Restart the API manually after backend code changes.

## Provider configuration

Set `LLM_PROVIDER=openai`, `gemini`, or `groq` in `backend/.env`. OpenAI uses `text-embedding-3-small` and `gpt-4.1-mini`; Gemini uses `gemini-embedding-001` and `gemini-2.5-flash`; Groq generates answers with `llama-3.3-70b-versatile` and uses the local `all-MiniLM-L6-v2` model for embeddings. The first Groq-mode run downloads that embedding model once. Set the matching API key. Chroma and SQLite data are stored in `backend/data/`.

## Notes

- This MVP accepts text-based PDFs. Scanned/image-only PDFs need OCR, which is not included yet.
- Files are limited to 25 MB by default (`MAX_UPLOAD_MB`). The original PDF is not retained; extracted chunks are stored locally.
- Retrieval uses cosine distance in Chroma. Answers include source passages with page numbers and can say when the document does not contain enough evidence.
- Do not expose the API directly to the public internet without adding authentication, rate limiting, and appropriate data controls.
