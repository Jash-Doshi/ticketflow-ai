from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import require_agent
from app.database import get_db
from app.models import KBDocument, RagLog, Ticket, User
from app.schemas import AnalyticsOut, TopCustomerOut

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("", response_model=AnalyticsOut)
def get_analytics(
    db: Session = Depends(get_db),
    _: User = Depends(require_agent),
):
    total_tickets = db.query(func.count(Ticket.id)).scalar() or 0

    status_rows = (
        db.query(Ticket.status, func.count(Ticket.id))
        .group_by(Ticket.status)
        .all()
    )
    by_status = {row[0]: row[1] for row in status_rows}

    category_rows = (
        db.query(Ticket.category, func.count(Ticket.id))
        .group_by(Ticket.category)
        .all()
    )
    by_category = {row[0]: row[1] for row in category_rows}

    top_rows = (
        db.query(
            User.id,
            User.name,
            User.email,
            func.count(Ticket.id).label("ticket_count"),
        )
        .join(Ticket, Ticket.user_id == User.id)
        .group_by(User.id, User.name, User.email)
        .order_by(func.count(Ticket.id).desc())
        .limit(5)
        .all()
    )
    top_customers = [
        TopCustomerOut(
            user_id=row.id,
            name=row.name,
            email=row.email,
            ticket_count=row.ticket_count,
        )
        for row in top_rows
    ]

    kb_documents = db.query(func.count(KBDocument.id)).scalar() or 0

    rag_total = db.query(func.count(RagLog.id)).scalar() or 0
    rag_escalated = (
        db.query(func.count(RagLog.id)).filter(RagLog.escalated.is_(True)).scalar() or 0
    )
    avg_latency = db.query(func.avg(RagLog.latency_ms)).scalar() or 0.0
    escalation_rate = round((rag_escalated / rag_total) * 100, 1) if rag_total else 0.0

    return AnalyticsOut(
        total_tickets=total_tickets,
        by_status=by_status,
        by_category=by_category,
        top_customers=top_customers,
        kb_documents=kb_documents,
        rag_drafts_generated=rag_total,
        rag_escalation_rate=escalation_rate,
        avg_rag_latency_ms=round(float(avg_latency), 1),
    )