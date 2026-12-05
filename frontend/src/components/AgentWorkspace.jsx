import { useEffect, useState } from "react";
import { api } from "../api";

const STATUSES = ["open", "in_progress", "resolved", "closed"];
const CATEGORIES = ["billing", "technical", "account", "refund", "general"];

export default function AgentWorkspace() {
  const [activeTab, setActiveTab] = useState("tickets");

  // Tickets & RAG state
  const [tickets, setTickets] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [selectedTicket, setSelectedTicket] = useState(null);
  const [drafts, setDrafts] = useState([]);
  const [draftLoading, setDraftLoading] = useState(false);
  const [ticketError, setTicketError] = useState("");

  // Knowledge Base state
  const [kbDocs, setKbDocs] = useState([]);
  const [kbFile, setKbFile] = useState(null);
  const [kbLoading, setKbLoading] = useState(false);
  const [kbError, setKbError] = useState("");
  const [kbMsg, setKbMsg] = useState("");

  // Analytics state
  const [analytics, setAnalytics] = useState(null);
  const [analyticsError, setAnalyticsError] = useState("");

  const limit = 8;

  async function loadTickets() {
    setTicketError("");
    try {
      const data = await api.listTickets({
        page,
        limit,
        status: statusFilter,
        category: categoryFilter,
      });
      setTickets(data.items);
      setTotal(data.total);
      if (selectedTicket) {
        const refreshed = data.items.find((t) => t.id === selectedTicket.id);
        if (refreshed) setSelectedTicket(refreshed);
      }
    } catch (err) {
      setTicketError(err.message);
    }
  }

  async function loadDrafts(ticketId) {
    try {
      const logs = await api.listTicketDrafts(ticketId);
      setDrafts(logs);
    } catch {
      setDrafts([]);
    }
  }

  async function loadKbDocs() {
    setKbError("");
    try {
      const docs = await api.listKbDocs();
      setKbDocs(docs);
    } catch (err) {
      setKbError(err.message);
    }
  }

  async function loadAnalytics() {
    setAnalyticsError("");
    try {
      const data = await api.getAnalytics();
      setAnalytics(data);
    } catch (err) {
      setAnalyticsError(err.message);
    }
  }

  useEffect(() => {
    if (activeTab === "tickets") loadTickets();
    if (activeTab === "kb") loadKbDocs();
    if (activeTab === "analytics") loadAnalytics();
  }, [activeTab, page, statusFilter, categoryFilter]);

  function handleSelectTicket(ticket) {
    setSelectedTicket(ticket);
    setTicketError("");
    loadDrafts(ticket.id);
  }

  async function handleStatusChange(newStatus) {
    if (!selectedTicket) return;
    setTicketError("");
    try {
      const updated = await api.updateTicketStatus(selectedTicket.id, newStatus);
      setSelectedTicket(updated);
      setTickets((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
    } catch (err) {
      setTicketError(err.message);
    }
  }

  async function handleGenerateDraft() {
    if (!selectedTicket) return;
    setDraftLoading(true);
    setTicketError("");
    try {
      await api.draftTicketReply(selectedTicket.id);
      await loadDrafts(selectedTicket.id);
    } catch (err) {
      setTicketError(err.message);
    } finally {
      setDraftLoading(false);
    }
  }

  async function handleUploadKb(e) {
    e.preventDefault();
    if (!kbFile) return;
    setKbLoading(true);
    setKbError("");
    setKbMsg("");
    try {
      const uploaded = await api.uploadKbDoc(kbFile);
      setKbMsg(`Indexed "${uploaded.filename}" into ${uploaded.chunk_count} chunks.`);
      setKbFile(null);
      e.target.reset();
      await loadKbDocs();
    } catch (err) {
      setKbError(err.message);
    } finally {
      setKbLoading(false);
    }
  }

  async function handleDeleteKb(docId) {
    setKbError("");
    try {
      await api.deleteKbDoc(docId);
      setKbDocs((prev) => prev.filter((d) => d.id !== docId));
    } catch (err) {
      setKbError(err.message);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / limit));

  return (
    <div className="stack-lg">
      <div className="nav-tabs">
        <button
          type="button"
          className={activeTab === "tickets" ? "tab active" : "tab"}
          onClick={() => setActiveTab("tickets")}
        >
          Tickets &amp; RAG Copilot
        </button>
        <button
          type="button"
          className={activeTab === "kb" ? "tab active" : "tab"}
          onClick={() => setActiveTab("kb")}
        >
          Knowledge Base
        </button>
        <button
          type="button"
          className={activeTab === "analytics" ? "tab active" : "tab"}
          onClick={() => setActiveTab("analytics")}
        >
          SQL Analytics
        </button>
      </div>

      {activeTab === "tickets" && (
        <div className="two-col">
          <section className="card">
            <div className="row-between">
              <h2>Ticket Queue ({total})</h2>
              <div className="filter-row">
                <select
                  value={statusFilter}
                  onChange={(e) => {
                    setPage(1);
                    setStatusFilter(e.target.value);
                  }}
                >
                  <option value="">All Statuses</option>
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {s.replace("_", " ")}
                    </option>
                  ))}
                </select>
                <select
                  value={categoryFilter}
                  onChange={(e) => {
                    setPage(1);
                    setCategoryFilter(e.target.value);
                  }}
                >
                  <option value="">All Categories</option>
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {tickets.length === 0 ? (
              <p className="muted">No tickets match these filters.</p>
            ) : (
              <div className="ticket-list">
                {tickets.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    className={
                      selectedTicket?.id === t.id
                        ? "ticket-item clickable selected"
                        : "ticket-item clickable"
                    }
                    onClick={() => handleSelectTicket(t)}
                  >
                    <div className="row-between">
                      <strong>
                        #{t.id} {t.subject}
                      </strong>
                      <span className={`badge status-${t.status}`}>
                        {t.status.replace("_", " ")}
                      </span>
                    </div>
                    <div className="meta-row">
                      <span className="tag">{t.category}</span>
                      <span className="muted">
                        User #{t.user_id} · {new Date(t.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            )}

            {totalPages > 1 && (
              <div className="pagination">
                <button
                  type="button"
                  className="btn"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  Prev
                </button>
                <span className="muted">
                  Page {page} of {totalPages}
                </span>
                <button
                  type="button"
                  className="btn"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </button>
              </div>
            )}
          </section>

          <section className="card">
            {!selectedTicket ? (
              <div className="empty-state">
                <h3>Select a ticket</h3>
                <p className="muted">
                  Pick any ticket from the queue to update its status or generate a grounded AI draft reply with source citations.
                </p>
              </div>
            ) : (
              <div className="stack">
                <div className="row-between">
                  <h2>
                    #{selectedTicket.id} {selectedTicket.subject}
                  </h2>
                  <select
                    value={selectedTicket.status}
                    onChange={(e) => handleStatusChange(e.target.value)}
                  >
                    {STATUSES.map((s) => (
                      <option key={s} value={s}>
                        {s.replace("_", " ")}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="meta-row">
                  <span className="tag">{selectedTicket.category}</span>
                  <span className="muted">
                    Created {new Date(selectedTicket.created_at).toLocaleString()}
                  </span>
                </div>

                <div className="ticket-body">{selectedTicket.description}</div>

                {ticketError && <div className="alert error">{ticketError}</div>}

                <div className="row-between">
                  <h3>RAG Copilot Drafts</h3>
                  <button
                    type="button"
                    className="btn primary"
                    onClick={handleGenerateDraft}
                    disabled={draftLoading}
                  >
                    {draftLoading ? "Generating..." : "Generate Grounded Draft"}
                  </button>
                </div>

                {drafts.length === 0 ? (
                  <p className="muted">
                    No drafts generated yet. Upload policy docs in the Knowledge Base tab, then click Generate Grounded Draft.
                  </p>
                ) : (
                  <div className="stack">
                    {drafts.map((log) => (
                      <div
                        key={log.id}
                        className={log.escalated ? "draft-box escalated" : "draft-box"}
                      >
                        <div className="row-between">
                          <span
                            className={
                              log.escalated ? "badge badge-warn" : "badge badge-ok"
                            }
                          >
                            {log.escalated ? "ESCALATED" : "GROUNDED REPLY"}
                          </span>
                          <span className="muted">
                            {log.latency_ms} ms ·{" "}
                            {new Date(log.created_at).toLocaleTimeString()}
                          </span>
                        </div>
                        <p className="draft-text">{log.draft_reply}</p>

                        {log.sources.length > 0 && (
                          <div className="sources-block">
                            <strong className="sources-title">
                              Cited Policy Chunks ({log.sources.length})
                            </strong>
                            {log.sources.map((src, idx) => (
                              <div key={idx} className="source-item">
                                <div className="row-between">
                                  <code>
                                    [{src.source} #{src.chunk_index}]
                                  </code>
                                  <span className="muted">
                                    distance: {src.distance}
                                  </span>
                                </div>
                                <p className="source-excerpt">{src.excerpt}</p>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>
        </div>
      )}

      {activeTab === "kb" && (
        <div className="two-col">
          <section className="card">
            <h2>Upload Policy Document</h2>
            <p className="muted">
              Supported formats: <code>.pdf</code>, <code>.txt</code>, <code>.md</code>. Files are chunked and indexed in ChromaDB.
            </p>
            <form onSubmit={handleUploadKb} className="stack">
              <input
                type="file"
                accept=".pdf,.txt,.md"
                onChange={(e) => setKbFile(e.target.files?.[0] || null)}
                required
              />
              {kbError && <div className="alert error">{kbError}</div>}
              {kbMsg && <div className="alert success">{kbMsg}</div>}
              <button
                type="submit"
                className="btn primary"
                disabled={kbLoading || !kbFile}
              >
                {kbLoading ? "Indexing..." : "Upload & Index"}
              </button>
            </form>
          </section>

          <section className="card">
            <h2>Indexed Knowledge Base ({kbDocs.length})</h2>
            {kbDocs.length === 0 ? (
              <p className="muted">No policy documents uploaded yet.</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Filename</th>
                    <th>Chunks</th>
                    <th>Uploaded</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {kbDocs.map((doc) => (
                    <tr key={doc.id}>
                      <td>{doc.filename}</td>
                      <td>{doc.chunk_count}</td>
                      <td>{new Date(doc.created_at).toLocaleDateString()}</td>
                      <td>
                        <button
                          type="button"
                          className="btn danger-sm"
                          onClick={() => handleDeleteKb(doc.id)}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        </div>
      )}

      {activeTab === "analytics" && (
        <div className="stack-lg">
          {analyticsError && <div className="alert error">{analyticsError}</div>}
          {!analytics ? (
            <p className="muted">Loading analytics...</p>
          ) : (
            <>
              <div className="stats-grid">
                <div className="card stat-card">
                  <span className="muted">Total Tickets</span>
                  <strong>{analytics.total_tickets}</strong>
                </div>
                <div className="card stat-card">
                  <span className="muted">KB Documents</span>
                  <strong>{analytics.kb_documents}</strong>
                </div>
                <div className="card stat-card">
                  <span className="muted">RAG Drafts Generated</span>
                  <strong>{analytics.rag_drafts_generated}</strong>
                </div>
                <div className="card stat-card">
                  <span className="muted">Escalation Rate</span>
                  <strong>{analytics.rag_escalation_rate}%</strong>
                </div>
                <div className="card stat-card">
                  <span className="muted">Avg RAG Latency</span>
                  <strong>{analytics.avg_rag_latency_ms} ms</strong>
                </div>
              </div>

              <div className="two-col">
                <section className="card">
                  <h3>Tickets by Status &amp; Category</h3>
                  <div className="breakdown-grid">
                    <div>
                      <h4>By Status</h4>
                      {Object.keys(analytics.by_status).length === 0 ? (
                        <p className="muted">No data yet.</p>
                      ) : (
                        <ul className="kv-list">
                          {Object.entries(analytics.by_status).map(([k, v]) => (
                            <li key={k}>
                              <span>{k.replace("_", " ")}</span>
                              <strong>{v}</strong>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                    <div>
                      <h4>By Category</h4>
                      {Object.keys(analytics.by_category).length === 0 ? (
                        <p className="muted">No data yet.</p>
                      ) : (
                        <ul className="kv-list">
                          {Object.entries(analytics.by_category).map(([k, v]) => (
                            <li key={k}>
                              <span>{k}</span>
                              <strong>{v}</strong>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                </section>

                <section className="card">
                  <h3>Top Customers (SQL JOIN + GROUP BY)</h3>
                  {analytics.top_customers.length === 0 ? (
                    <p className="muted">No customer tickets yet.</p>
                  ) : (
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Customer</th>
                          <th>Email</th>
                          <th>Tickets</th>
                        </tr>
                      </thead>
                      <tbody>
                        {analytics.top_customers.map((c) => (
                          <tr key={c.user_id}>
                            <td>{c.name}</td>
                            <td>{c.email}</td>
                            <td>{c.ticket_count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </section>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}