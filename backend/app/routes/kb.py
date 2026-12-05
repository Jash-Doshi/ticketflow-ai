from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.auth import require_agent
from app.database import get_db
from app.models import KBDocument, User
from app.schemas import KBDocOut
from app.services.rag import delete_document_chunks, extract_text, index_document

router = APIRouter(prefix="/kb", tags=["knowledge-base"])

ALLOWED_EXTENSIONS = (".pdf", ".txt", ".md")


@router.post("/upload", response_model=KBDocOut, status_code=status.HTTP_201_CREATED)
async def upload_kb_doc(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_agent),
):
    filename = (file.filename or "").strip()
    if not filename or not filename.lower().endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .pdf, .txt, and .md files are supported",
        )

    content = await file.read()
    text = extract_text(filename, content)
    if not text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not extract readable text from file",
        )

    kb_doc = KBDocument(
        filename=filename,
        chunk_count=0,
        uploaded_by=current_user.id,
    )
    db.add(kb_doc)
    db.commit()
    db.refresh(kb_doc)

    chunk_count = index_document(kb_doc.id, filename, text)
    kb_doc.chunk_count = chunk_count
    db.commit()
    db.refresh(kb_doc)
    return kb_doc


@router.get("/docs", response_model=list[KBDocOut])
def list_kb_docs(
    db: Session = Depends(get_db),
    _: User = Depends(require_agent),
):
    return db.query(KBDocument).order_by(KBDocument.created_at.desc()).all()


@router.delete("/docs/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_kb_doc(
    doc_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_agent),
):
    kb_doc = db.query(KBDocument).filter(KBDocument.id == doc_id).first()
    if not kb_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    delete_document_chunks(doc_id)
    db.delete(kb_doc)
    db.commit()