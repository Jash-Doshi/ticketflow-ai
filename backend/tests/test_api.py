from app.services import rag


def register_and_login(client, name, email, password="password123", role="customer"):
    reg = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password, "role": role},
    )
    assert reg.status_code == 201
    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_auth_flow_and_errors(client):
    assert client.get("/auth/me").status_code == 401

    headers = register_and_login(client, "Riya Shah", "riya@example.com")
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "riya@example.com"
    assert me.json()["role"] == "customer"

    dup = client.post(
        "/auth/register",
        json={
            "name": "Riya Duplicate",
            "email": "riya@example.com",
            "password": "password123",
            "role": "customer",
        },
    )
    assert dup.status_code == 409

    bad_login = client.post(
        "/auth/login",
        json={"email": "riya@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401


def test_ticket_crud_and_role_permissions(client):
    cust1 = register_and_login(client, "Aarav", "aarav@example.com", role="customer")
    cust2 = register_and_login(client, "Meera", "meera@example.com", role="customer")
    agent = register_and_login(client, "Kabir", "kabir@example.com", role="agent")

    created = client.post(
        "/tickets",
        headers=cust1,
        json={
            "subject": "Double charge on monthly invoice",
            "description": "My card was charged twice for the Pro plan this morning.",
            "category": "billing",
        },
    )
    assert created.status_code == 201
    ticket_id = created.json()["id"]

    # Customer 2 cannot read Customer 1's ticket
    assert client.get(f"/tickets/{ticket_id}", headers=cust2).status_code == 403
    assert client.get("/tickets", headers=cust2).json()["total"] == 0

    # Customer cannot change ticket status or view analytics
    assert (
        client.patch(
            f"/tickets/{ticket_id}/status",
            headers=cust1,
            json={"status": "resolved"},
        ).status_code
        == 403
    )
    assert client.get("/analytics", headers=cust1).status_code == 403

    # Agent sees all tickets and can update status
    agent_list = client.get("/tickets", headers=agent)
    assert agent_list.status_code == 200
    assert agent_list.json()["total"] == 1

    updated = client.patch(
        f"/tickets/{ticket_id}/status",
        headers=agent,
        json={"status": "in_progress"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "in_progress"


def test_kb_rag_draft_escalation_and_analytics(client, monkeypatch):
    customer = register_and_login(client, "Neha", "neha@example.com", role="customer")
    agent = register_and_login(client, "Dev", "dev@example.com", role="agent")

    policy_text = (
        "Refund Policy: Customers can request a full refund within 14 days of purchase. "
        "Approved refunds are processed back to the original payment method in 5 to 7 business days."
    ).encode("utf-8")

    # Customer cannot upload KB files
    denied = client.post(
        "/kb/upload",
        headers=customer,
        files={"file": ("refund_policy.txt", policy_text, "text/plain")},
    )
    assert denied.status_code == 403

    # Agent gets 400 on unsupported extension
    bad_ext = client.post(
        "/kb/upload",
        headers=agent,
        files={"file": ("malware.exe", b"binary", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Agent uploads valid policy doc
    uploaded = client.post(
        "/kb/upload",
        headers=agent,
        files={"file": ("refund_policy.txt", policy_text, "text/plain")},
    )
    assert uploaded.status_code == 201
    doc_id = uploaded.json()["id"]
    assert uploaded.json()["chunk_count"] >= 1

    # Mock Gemini call so tests run offline without API spend
    monkeypatch.setattr(
        rag,
        "call_llm",
        lambda prompt: "You can request a full refund within 14 days, processed in 5 to 7 business days [refund_policy.txt #0].",
    )

    in_scope = client.post(
        "/tickets",
        headers=customer,
        json={
            "subject": "Refund request for recent order",
            "description": "I bought the plan 4 days ago and want a full refund. How long will it take?",
            "category": "refund",
        },
    ).json()

    draft = client.post(f"/tickets/{in_scope['id']}/draft-reply", headers=agent)
    assert draft.status_code == 200
    body = draft.json()
    assert body["escalated"] is False
    assert len(body["sources"]) >= 1
    assert "[refund_policy.txt #0]" in body["draft_reply"]

    history = client.get(f"/tickets/{in_scope['id']}/drafts", headers=agent)
    assert history.status_code == 200
    assert len(history.json()) == 1

    # Unrelated ticket triggers distance-threshold escalation guardrail
    out_of_scope = client.post(
        "/tickets",
        headers=customer,
        json={
            "subject": "Liquid nitrogen boiling point on Saturn",
            "description": "Can you explain the atmospheric pressure and cryogenic physics on Saturn's moons?",
            "category": "general",
        },
    ).json()

    escalated = client.post(f"/tickets/{out_of_scope['id']}/draft-reply", headers=agent)
    assert escalated.status_code == 200
    assert escalated.json()["escalated"] is True
    assert escalated.json()["sources"] == []

    # Verify SQL analytics reflects tickets, KB docs, and RAG logs
    stats = client.get("/analytics", headers=agent)
    assert stats.status_code == 200
    data = stats.json()
    assert data["total_tickets"] == 2
    assert data["kb_documents"] == 1
    assert data["rag_drafts_generated"] == 2
    assert data["rag_escalation_rate"] == 50.0
    assert len(data["top_customers"]) == 1

    # Clean delete of KB document
    deleted = client.delete(f"/kb/docs/{doc_id}", headers=agent)
    assert deleted.status_code == 204