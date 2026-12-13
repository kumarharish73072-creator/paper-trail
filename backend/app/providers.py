from functools import lru_cache
import os

from .config import PROVIDER


@lru_cache(maxsize=1)
def _client():
    if PROVIDER == "openai":
        from openai import OpenAI
        return OpenAI()
    if PROVIDER == "groq":
        from openai import OpenAI
        return OpenAI(
            api_key=os.getenv("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
        )
    if PROVIDER == "gemini":
        from google import genai
        return genai.Client()
    raise ValueError("LLM_PROVIDER must be 'openai' or 'gemini'.")


def embed_texts(texts: list[str]) -> list[list[float]]:
    if PROVIDER == "groq":
        # Groq provides the answer-generation API; create vectors locally so
        # Groq mode needs only a Groq API key and does not rely on an embedding API.
        return _local_embeddings(texts)

    client = _client()
    if PROVIDER == "openai":
        result = client.embeddings.create(model="text-embedding-3-small", input=texts)
        return [item.embedding for item in result.data]
    result = client.models.embed_content(model="gemini-embedding-001", contents=texts)
    return [item.values for item in result.embeddings]


@lru_cache(maxsize=1)
def _local_embeddings_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")


def _local_embeddings(texts: list[str]) -> list[list[float]]:
    vectors = _local_embeddings_model().encode(
        texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
    )
    return vectors.tolist()


def answer_question(question: str, passages: list[dict], history: list[dict]) -> str:
    context = "\n\n".join(
        f"[Source {i} | {p['name']} | page {p['page']}]\n{p['text']}"
        for i, p in enumerate(passages, 1)
    )
    prior = "\n".join(f"{m['role']}: {m['content']}" for m in history[-6:])
    prompt = f"""You answer questions about user-provided documents. Use only the source passages below for factual claims. If they do not support an answer, say so plainly. Cite supporting material inline as [Source 1, page 2]. Do not invent citations. Keep the answer clear and concise.

Recent conversation:
{prior or '(none)'}

Source passages:
{context or '(no passages retrieved)'}

Question: {question}"""
    client = _client()
    if PROVIDER == "openai":
        result = client.responses.create(model="gpt-4.1-mini", input=prompt)
        return result.output_text.strip()
    if PROVIDER == "groq":
        result = client.chat.completions.create(
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        return result.choices[0].message.content.strip()
    result = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
    return (result.text or "I couldn't produce an answer from the available passages.").strip()
