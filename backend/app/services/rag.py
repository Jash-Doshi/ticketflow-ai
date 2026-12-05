import io
import time
import chromadb
from google import genai
from pypdf import PdfReader

from app import config

_chroma_client = None


def get_collection():
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(path=config.CHROMA_DIR)
    return _chroma_client.get_or_create_collection(
        name="kb_chunks",
        metadata={"hnsw:space": "cosine"},
    )


def reset_chroma_client():
    global _chroma_client
    _chroma_client = None


def extract_text(filename: str, content: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        return "\n\n".join(p for p in pages if p)
    return content.decode("utf-8", errors="ignore").strip()


def chunk_text(
    text: str,
    chunk_size: int = config.CHUNK_SIZE,
    overlap: int = config.CHUNK_OVERLAP,
) -> list[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []

    chunks: list[str] = []
    start = 0
    step = max(chunk_size - overlap, 1)
    while start < len(cleaned):
        end = start + chunk_size
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(cleaned):
            break
        start += step
    return chunks


def index_document(doc_id: int, filename: str, text: str) -> int:
    chunks = chunk_text(text)
    if not chunks:
        return 0

    collection = get_collection()
    ids = [f"doc_{doc_id}_chunk_{i}" for i in range(len(chunks))]
    metadatas = [
        {"doc_id": doc_id, "source": filename, "chunk_index": i}
        for i in range(len(chunks))
    ]
    collection.upsert(ids=ids, documents=chunks, metadatas=metadatas)
    return len(chunks)


def delete_document_chunks(doc_id: int) -> None:
    collection = get_collection()
    collection.delete(where={"doc_id": doc_id})


def retrieve_chunks(query: str, top_k: int = config.RAG_TOP_K) -> list[dict]:
    collection = get_collection()
    count = collection.count()
    if count == 0:
        return []

    results = collection.query(
        query_texts=[query],
        n_results=min(top_k, count),
        include=["documents", "metadatas", "distances"],
    )

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    matches = []
    for doc, meta, dist in zip(docs, metas, dists):
        matches.append(
            {
                "source": meta.get("source", "unknown"),
                "chunk_index": int(meta.get("chunk_index", 0)),
                "distance": round(float(dist), 4),
                "excerpt": doc,
            }
        )
    return matches


def call_llm(prompt: str) -> str:
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    response = client.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=prompt,
    )
    return (response.text or "").strip()


def generate_grounded_reply(subject: str, description: str) -> dict:
    start = time.perf_counter()
    query = f"{subject}\n{description}".strip()
    retrieved = retrieve_chunks(query)

    relevant = [
        chunk for chunk in retrieved if chunk["distance"] <= config.RAG_DISTANCE_THRESHOLD
    ]

    if not relevant:
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {
            "draft_reply": (
                "No matching policy was found in the knowledge base. "
                "Please escalate this ticket to a senior support specialist."
            ),
            "escalated": True,
            "sources": [],
            "latency_ms": latency_ms,
        }

    context_blocks = [
        f"[{c['source']} #{c['chunk_index']}]\n{c['excerpt']}" for c in relevant
    ]
    context_text = "\n\n".join(context_blocks)

    prompt = (
        "You are a customer support copilot. Draft a concise, polite reply to the ticket "
        "using ONLY the policy excerpts below.\n"
        "Rules:\n"
        "1. Do not invent facts, timelines, prices, or exceptions not present in the excerpts.\n"
        "2. Cite supporting sources inline using the exact format [filename #chunk_index].\n"
        "3. If the excerpts do not actually answer the customer's question, respond ONLY with: "
        "ESCALATE: No matching policy covers this request.\n\n"
        f"Policy Excerpts:\n{context_text}\n\n"
        f"Ticket Subject: {subject}\n"
        f"Ticket Description: {description}\n\n"
        "Draft Reply:"
    )

    draft = call_llm(prompt)
    latency_ms = round((time.perf_counter() - start) * 1000, 1)

    if draft.upper().startswith("ESCALATE:"):
        return {
            "draft_reply": (
                "Existing policy documents do not cover this request. "
                "Please escalate this ticket to a senior support specialist."
            ),
            "escalated": True,
            "sources": relevant,
            "latency_ms": latency_ms,
        }

    return {
        "draft_reply": draft,
        "escalated": False,
        "sources": relevant,
        "latency_ms": latency_ms,
    }