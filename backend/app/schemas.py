from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: Literal["customer", "agent"] = "customer"


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


TicketCategory = Literal["billing", "technical", "account", "refund", "general"]
TicketStatus = Literal["open", "in_progress", "resolved", "closed"]


class TicketCreate(BaseModel):
    subject: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=5000)
    category: TicketCategory = "general"


class TicketStatusUpdate(BaseModel):
    status: TicketStatus


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    subject: str
    description: str
    category: str
    status: str
    created_at: datetime
    updated_at: datetime


class PaginatedTickets(BaseModel):
    items: list[TicketOut]
    total: int
    page: int
    limit: int


class TopCustomerOut(BaseModel):
    user_id: int
    name: str
    email: str
    ticket_count: int


class AnalyticsOut(BaseModel):
    total_tickets: int
    by_status: dict[str, int]
    by_category: dict[str, int]
    top_customers: list[TopCustomerOut]
    kb_documents: int
    rag_drafts_generated: int
    rag_escalation_rate: float
    avg_rag_latency_ms: float


class KBDocOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    chunk_count: int
    uploaded_by: int
    created_at: datetime


class SourceChunkOut(BaseModel):
    source: str
    chunk_index: int
    distance: float
    excerpt: str


class DraftReplyOut(BaseModel):
    ticket_id: int
    draft_reply: str
    escalated: bool
    sources: list[SourceChunkOut]
    latency_ms: float


class RagLogOut(BaseModel):
    id: int
    ticket_id: int
    draft_reply: str
    escalated: bool
    sources: list[SourceChunkOut]
    latency_ms: float
    created_at: datetime