import json
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_agent
from app.database import get_db
from app.models import RagLog, Ticket, User
from app.schemas import (
    DraftReplyOut,
    PaginatedTickets,
    RagLogOut,
    TicketCategory,
    TicketCreate,
    TicketOut,
    TicketStatus,
    TicketStatusUpdate,
)
from app.services.rag import generate_grounded_reply

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = Ticket(
        user_id=current_user.id,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        category=payload.category,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("", response_model=PaginatedTickets)
def list_tickets(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    status_filter: TicketStatus | None = Query(default=None, alias="status"),
    category: TicketCategory | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Ticket)

    if current_user.role != "agent":
        query = query.filter(Ticket.user_id == current_user.id)

    if status_filter:
        query = query.filter(Ticket.status == status_filter)
    if category:
        query = query.filter(Ticket.category == category)

    total = query.count()
    items = (
        query.order_by(Ticket.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return PaginatedTickets(items=items, total=total, page=page, limit=limit)


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    if current_user.role != "agent" and ticket.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own tickets",
        )
    return ticket


@router.patch("/{ticket_id}/status", response_model=TicketOut)
def update_ticket_status(
    ticket_id: int,
    payload: TicketStatusUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_agent),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    ticket.status = payload.status
    db.commit()
    db.refresh(ticket)
    return ticket


@router.post("/{ticket_id}/draft-reply", response_model=DraftReplyOut)
def draft_ticket_reply(
    ticket_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_agent),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    try:
        result = generate_grounded_reply(ticket.subject, ticket.description)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )

    rag_log = RagLog(
        ticket_id=ticket.id,
        draft_reply=result["draft_reply"],
        sources=json.dumps(result["sources"]),
        escalated=result["escalated"],
        latency_ms=result["latency_ms"],
    )
    db.add(rag_log)
    db.commit()

    return DraftReplyOut(
        ticket_id=ticket.id,
        draft_reply=result["draft_reply"],
        escalated=result["escalated"],
        sources=result["sources"],
        latency_ms=result["latency_ms"],
    )


@router.get("/{ticket_id}/drafts", response_model=list[RagLogOut])
def list_ticket_drafts(
    ticket_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_agent),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    logs = (
        db.query(RagLog)
        .filter(RagLog.ticket_id == ticket_id)
        .order_by(RagLog.created_at.desc())
        .all()
    )
    return [
        RagLogOut(
            id=log.id,
            ticket_id=log.ticket_id,
            draft_reply=log.draft_reply,
            escalated=log.escalated,
            sources=json.loads(log.sources),
            latency_ms=log.latency_ms,
            created_at=log.created_at,
        )
        for log in logs
    ]