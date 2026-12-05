import { useEffect, useState } from "react";
import { api } from "../api";

const CATEGORIES = ["billing", "technical", "account", "refund", "general"];

export default function CustomerPortal() {
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("general");
  const [submitting, setSubmitting] = useState(false);
  const [formMsg, setFormMsg] = useState("");
  const [error, setError] = useState("");

  const [tickets, setTickets] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const limit = 8;

  async function loadTickets(targetPage = page, targetStatus = statusFilter) {
    setLoading(true);
    setError("");
    try {
      const data = await api.listTickets({
        page: targetPage,
        limit,
        status: targetStatus,
      });
      setTickets(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadTickets(page, statusFilter);
  }, [page, statusFilter]);

  async function handleCreate(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    setFormMsg("");

    try {
      await api.createTicket({ subject, description, category });
      setSubject("");
      setDescription("");
      setCategory("general");
      setFormMsg("Ticket submitted successfully.");
      setPage(1);
      await loadTickets(1, statusFilter);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / limit));

  return (
    <div className="two-col">
      <section className="card">
        <h2>Submit a Support Ticket</h2>
        <p className="muted">Describe your issue and our support team will respond.</p>

        <form onSubmit={handleCreate} className="stack">
          <label className="field">
            <span>Subject</span>
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="e.g., Charged twice on monthly invoice"
              minLength={5}
              maxLength={200}
              required
            />
          </label>

          <label className="field">
            <span>Category</span>
            <select value={category} onChange={(e) => setCategory(e.target.value)}>
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat.charAt(0).toUpperCase() + cat.slice(1)}
                </option>
              ))}
            </select>
          </label>

          <label className="field">
            <span>Description</span>
            <textarea
              rows={5}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Include relevant details, dates, or error codes..."
              minLength={10}
              maxLength={5000}
              required
            />
          </label>

          {error && <div className="alert error">{error}</div>}
          {formMsg && <div className="alert success">{formMsg}</div>}

          <button type="submit" className="btn primary" disabled={submitting}>
            {submitting ? "Submitting..." : "Submit Ticket"}
          </button>
        </form>
      </section>

      <section className="card">
        <div className="row-between">
          <h2>My Tickets ({total})</h2>
          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
          >
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="in_progress">In Progress</option>
            <option value="resolved">Resolved</option>
            <option value="closed">Closed</option>
          </select>
        </div>

        {loading ? (
          <p className="muted">Loading tickets...</p>
        ) : tickets.length === 0 ? (
          <p className="muted">No tickets found yet.</p>
        ) : (
          <div className="ticket-list">
            {tickets.map((t) => (
              <article key={t.id} className="ticket-item">
                <div className="row-between">
                  <strong>
                    #{t.id} {t.subject}
                  </strong>
                  <span className={`badge status-${t.status}`}>
                    {t.status.replace("_", " ")}
                  </span>
                </div>
                <p className="ticket-desc">{t.description}</p>
                <div className="meta-row">
                  <span className="tag">{t.category}</span>
                  <span className="muted">
                    {new Date(t.created_at).toLocaleString()}
                  </span>
                </div>
              </article>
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
    </div>
  );
}