import React, { useCallback, useState } from "react";
import { Toast } from "./components/Common";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AdminPage } from "./pages/AdminPage";
import { AlertsPage } from "./pages/AlertsPage";
import { AssetsPage } from "./pages/AssetsPage";
import { DiagnosticsPage } from "./pages/DiagnosticsPage";
import { MaintenancePage } from "./pages/MaintenancePage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ReportsPage } from "./pages/ReportsPage";
import { WorkOrdersPage } from "./pages/WorkOrdersPage";

type PageId =
  | "overview"
  | "assets"
  | "monitoring"
  | "diagnostics"
  | "maintenance"
  | "workorders"
  | "alerts"
  | "reports"
  | "admin";

const PAGE_TITLES: Record<PageId, string> = {
  overview: "Operations overview",
  assets: "Asset register",
  monitoring: "Condition monitoring",
  diagnostics: "AI diagnostics",
  maintenance: "Maintenance intelligence",
  workorders: "Work orders",
  alerts: "Alerts & events",
  reports: "Reports & insights",
  admin: "Workspace & administration",
};

const OPERATIONS_NAV: Array<{ id: PageId; icon: string; label: string }> = [
  { id: "overview", icon: "▦", label: "Overview" },
  { id: "assets", icon: "◈", label: "Assets" },
  { id: "monitoring", icon: "⌁", label: "Condition monitoring" },
  { id: "diagnostics", icon: "⌕", label: "AI diagnostics" },
  { id: "maintenance", icon: "⚙", label: "Maintenance" },
  { id: "workorders", icon: "☷", label: "Work orders" },
  { id: "alerts", icon: "♧", label: "Alerts & events" },
];

const ADMIN_NAV: Array<{ id: PageId; icon: string; label: string }> = [
  { id: "reports", icon: "▤", label: "Reports" },
  { id: "admin", icon: "⌘", label: "Workspace" },
];

const Shell: React.FC = () => {
  const { user, loading, authError, refreshProfile } = useAuth();
  const [page, setPage] = useState<PageId>("overview");
  const [refreshKey, setRefreshKey] = useState(0);
  const [toast, setToast] = useState<{ message: string; isError?: boolean } | null>(null);

  const notify = useCallback((message: string, isError = false) => {
    setToast({ message, isError });
    window.setTimeout(() => {
      setToast((curr) => (curr?.message === message ? null : curr));
    }, 3500);
  }, []);

  if (loading) {
    return (
      <div className="auth-screen">
        <div className="muted">Loading PumpPulse AI workspace...</div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="auth-screen">
        <div className="auth-card">
          <div className="brand" style={{ padding: "0 0 14px" }}>
            <div className="brand-mark">P</div>
            <div>
              <b>PumpPulse AI</b>
              <small>ASSET INTELLIGENCE</small>
            </div>
          </div>
          <div className="callout red">
            {authError ||
              "No active backend session found. Configure VITE_AUTO_LOGIN_USERNAME and VITE_AUTO_LOGIN_PASSWORD in .env.local for direct local access."}
          </div>
          <button
            className="btn primary"
            style={{ width: "100%" }}
            type="button"
            onClick={() => refreshProfile()}
          >
            Retry connection
          </button>
        </div>
      </div>
    );
  }

  const navigate = (target: string) => {
    if (target in PAGE_TITLES) {
      setPage(target as PageId);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  const initials = (user.username || "U").slice(0, 2).toUpperCase();
  const orgLabel = user.organization_name || "Global Workspace";

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">P</div>
          <div>
            <b>PumpPulse AI</b>
            <small>ASSET INTELLIGENCE</small>
          </div>
        </div>

        <div className="nav-label">OPERATIONS</div>
        <nav className="nav" aria-label="Primary navigation">
          {OPERATIONS_NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={page === item.id ? "active" : ""}
              onClick={() => navigate(item.id)}
            >
              <span className="nav-icon">{item.icon}</span>
              <span className="nav-text">{item.label}</span>
            </button>
          ))}

          <div className="nav-label">INSIGHTS &amp; ADMIN</div>
          {ADMIN_NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={page === item.id ? "active" : ""}
              onClick={() => navigate(item.id)}
            >
              <span className="nav-icon">{item.icon}</span>
              <span className="nav-text">{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="side-foot">
          <span className="dot" />
          Workspace active
          <br />
          <br />
          {orgLabel}
          <br />
          {user.role}
        </div>
      </aside>

      <main>
        <header className="topbar">
          <div>
            <div className="crumb">{orgLabel} / Operations</div>
            <h1>{PAGE_TITLES[page]}</h1>
          </div>
          <div className="top-actions">
            <button
              className="btn"
              type="button"
              onClick={() => {
                setRefreshKey((k) => k + 1);
                notify("Workspace refreshed.");
              }}
            >
              ↻ Refresh
            </button>
            <div className="avatar" title={`${user.username} (${user.role})`}>
              {initials}
            </div>
          </div>
        </header>

        {page === "overview" && <OverviewPage onNavigate={navigate} refreshKey={refreshKey} />}
        {page === "assets" && <AssetsPage notify={notify} refreshKey={refreshKey} />}
        {page === "monitoring" && <MonitoringPage notify={notify} refreshKey={refreshKey} />}
        {page === "diagnostics" && (
          <DiagnosticsPage notify={notify} onNavigate={navigate} refreshKey={refreshKey} />
        )}
        {page === "maintenance" && (
          <MaintenancePage notify={notify} onNavigate={navigate} refreshKey={refreshKey} />
        )}
        {page === "workorders" && <WorkOrdersPage notify={notify} refreshKey={refreshKey} />}
        {page === "alerts" && <AlertsPage notify={notify} refreshKey={refreshKey} />}
        {page === "reports" && <ReportsPage notify={notify} refreshKey={refreshKey} />}
        {page === "admin" && <AdminPage notify={notify} refreshKey={refreshKey} />}

        <div className="footer">PumpPulse AI · Asset Health &amp; Maintenance Intelligence</div>
      </main>

      {toast && (
        <Toast
          message={toast.message}
          isError={toast.isError}
          onClose={() => setToast(null)}
        />
      )}
    </div>
  );
};

export const App: React.FC = () => (
  <AuthProvider>
    <Shell />
  </AuthProvider>
);

export default App;
