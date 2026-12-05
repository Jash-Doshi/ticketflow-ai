import { useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";
import AgentWorkspace from "./components/AgentWorkspace";
import AuthForm from "./components/AuthForm";
import CustomerPortal from "./components/CustomerPortal";

export default function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    async function restoreSession() {
      if (!getToken()) {
        setChecking(false);
        return;
      }
      try {
        const me = await api.getMe();
        setUser(me);
      } catch {
        setToken(null);
      } finally {
        setChecking(false);
      }
    }
    restoreSession();
  }, []);

  function handleLogout() {
    setToken(null);
    setUser(null);
  }

  if (checking) {
    return <div className="center-msg">Loading TicketFlow AI...</div>;
  }

  if (!user) {
    return <AuthForm onAuthSuccess={setUser} />;
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <strong>TicketFlow AI</strong>
          <span className="role-pill">{user.role}</span>
        </div>
        <div className="topbar-right">
          <span className="muted">
            {user.name} ({user.email})
          </span>
          <button type="button" className="btn" onClick={handleLogout}>
            Log Out
          </button>
        </div>
      </header>

      <main className="main-content">
        {user.role === "agent" ? <AgentWorkspace /> : <CustomerPortal />}
      </main>
    </div>
  );
}