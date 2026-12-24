from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile

from app.core.rag.ingest import DocumentIngestError, extract_text_from_bytes
from app.core.rag.vector_store import IndexedDocument

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB


@router.get("", response_model=list[IndexedDocument])
async def list_documents(request: Request) -> list[IndexedDocument]:
    store = request.app.state.knowledge_store
    return await store.list_documents()


@router.post("/upload", response_model=IndexedDocument, status_code=201)
async def upload_document(request: Request, file: UploadFile = File(...)) -> IndexedDocument:
    filename = Path(file.filename or "untitled.txt").name
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 20 MB limit")

    try:
        text = extract_text_from_bytes(filename, raw)
    except DocumentIngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    store = request.app.state.knowledge_store
    return await store.add_document(filename=filename, text=text)


@router.get("/search")
async def search_knowledge(
    request: Request,
    q: str = Query(..., min_length=1),
    top_k: int = Query(default=4, ge=1, le=12),
) -> list[dict[str, object]]:
    store = request.app.state.knowledge_store
    results = await store.search(q, top_k=top_k)
    return [asdict(r) for r in results]


@router.delete("/{document_id}")
async def delete_document(document_id: str, request: Request) -> dict[str, bool]:
    store = request.app.state.knowledge_store
    deleted = await store.delete_document(document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True}
