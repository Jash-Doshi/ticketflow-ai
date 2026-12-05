const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function getToken() {
  return localStorage.getItem("tf_token");
}

export function setToken(token) {
  if (token) {
    localStorage.setItem("tf_token", token);
  } else {
    localStorage.removeItem("tf_token");
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const isFormData = options.body instanceof FormData;
  if (!isFormData && options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return null;
  }

  const data = await res.json().catch(() => null);

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    if (data?.detail) {
      message = Array.isArray(data.detail)
        ? data.detail.map((err) => err.msg).join(", ")
        : data.detail;
    }
    throw new Error(message);
  }

  return data;
}

export const api = {
  register(payload) {
    return request("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  login(payload) {
    return request("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  getMe() {
    return request("/auth/me");
  },
  listTickets({ page = 1, limit = 10, status = "", category = "" } = {}) {
    const params = new URLSearchParams({ page: String(page), limit: String(limit) });
    if (status) params.set("status", status);
    if (category) params.set("category", category);
    return request(`/tickets?${params.toString()}`);
  },
  createTicket(payload) {
    return request("/tickets", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateTicketStatus(ticketId, status) {
    return request(`/tickets/${ticketId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
  },
  draftTicketReply(ticketId) {
    return request(`/tickets/${ticketId}/draft-reply`, {
      method: "POST",
    });
  },
  listTicketDrafts(ticketId) {
    return request(`/tickets/${ticketId}/drafts`);
  },
  listKbDocs() {
    return request("/kb/docs");
  },
  uploadKbDoc(file) {
    const formData = new FormData();
    formData.append("file", file);
    return request("/kb/upload", {
      method: "POST",
      body: formData,
    });
  },
  deleteKbDoc(docId) {
    return request(`/kb/docs/${docId}`, {
      method: "DELETE",
    });
  },
  getAnalytics() {
    return request("/analytics");
  },
};