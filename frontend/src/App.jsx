import { createContext, useContext, useEffect, useMemo, useState } from "react";
import * as React from "react";
import { Navigate, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api } from "./api";
import { useAuth } from "./AuthContext";
import DashboardPage from "./pages/DashboardPage";
import ScenarioLabPage from "./pages/ScenarioLabPage";
import WorkspacePage from "./pages/WorkspacePage";
import AuthPage from "./pages/AuthPage";

const DatasetContext = createContext(null);

export function useDataset() {
  return useContext(DatasetContext);
}

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error) {
    return { error };
  }
  componentDidCatch(error, info) {
    console.error("STRATIQ render error", error, info);
  }
  render() {
    if (this.state.error) {
      return (
        <div className="page">
          <h1>Something went wrong</h1>
          <pre className="small" style={{ whiteSpace: "pre-wrap" }}>{String(this.state.error)}</pre>
        </div>
      );
    }
    return this.props.children;
  }
}

function Layout({ children, datasets, selectedId, onSelect, onRefresh }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(true);

  return (
    <div className={`layout ${sidebarOpen ? "" : "sidebar-closed"}`}>
      <aside className={`sidebar ${sidebarOpen ? "" : "closed"}`}>
        <div className="brand">
          <img className="brand-logo" src="/stratiq-logo.png" alt="STRATIQ" />
          <span>
            STRATIQ
            <div className="tiny muted" style={{ fontWeight: 400 }}>Think Beyond Data.</div>
          </span>
          <button
            className="icon-btn sidebar-toggle"
            onClick={() => setSidebarOpen(false)}
            title="Close navigation"
            aria-label="Close navigation"
          >
            «
          </button>
        </div>

        <nav>
          <NavLink to="/dashboard" className="nav-link">Command Center</NavLink>
          <NavLink to="/scenarios" className="nav-link">Scenario Lab</NavLink>
          <NavLink to="/workspace" className="nav-link">AI Workspace</NavLink>
        </nav>

        <div className="divider" />
        <div className="sidebar-section">
          <div className="section-label">
            <span>Library</span>
            <button className="icon-btn" onClick={onRefresh} title="Refresh dataset list" aria-label="Refresh datasets">↻</button>
          </div>
          <select
            className="library-select"
            value={selectedId}
            onChange={(event) => onSelect(event.target.value)}
          >
            {datasets.length === 0 && <option value="">No datasets</option>}
            {datasets.map((dataset) => (
              <option key={dataset.id} value={dataset.id}>
                {dataset.filename} · {dataset.rows} rows
              </option>
            ))}
          </select>
        </div>

        <div className="spacer" />
        <div className="divider" />
        <div className="profile">
          <div className="avatar">
            {(user?.name || "U").split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase()}
          </div>
          <div className="profile-meta">
            <div className="name">{user?.name}</div>
            <div className="tiny muted">{user?.email}</div>
          </div>
          <button className="icon-btn" onClick={() => { logout(); navigate("/auth"); }} title="Sign out" aria-label="Sign out">
            ↗
          </button>
        </div>
      </aside>
      {!sidebarOpen && (
        <button
          className="nav-fab"
          onClick={() => setSidebarOpen(true)}
          title="Open navigation"
          aria-label="Open navigation"
        >
          ☰
        </button>
      )}
      <main style={{ minWidth: 0 }}>{children}</main>
    </div>
  );
}

export default function App() {
  const { user, loading } = useAuth();
  const [datasets, setDatasets] = useState([]);
  const [selectedId, setSelectedId] = useState(() => localStorage.getItem("neurosync_dataset") || "");

  const refreshDatasets = async () => {
    try {
      const res = await api.datasets();
      const list = res.data || [];
      setDatasets(list);
      if (!selectedId && list[0]) {
        setSelectedId(list[0].id);
        localStorage.setItem("neurosync_dataset", list[0].id);
      }
      if (selectedId && !list.some((d) => d.id === selectedId)) {
        const next = list[0]?.id || "";
        setSelectedId(next);
        localStorage.setItem("neurosync_dataset", next);
      }
    } catch {
      setDatasets([]);
    }
  };

  useEffect(() => {
    if (user) refreshDatasets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  const value = useMemo(() => ({ datasets, selectedId, setSelectedId, refreshDatasets }), [datasets, selectedId]);
  const location = useLocation();

  useEffect(() => {
    if (!user) {
      document.title = "STRATIQ — Think Beyond Data.";
      return;
    }
    const titles = {
      "/dashboard": "Executive Command Center · STRATIQ",
      "/scenarios": "Scenario Lab · STRATIQ",
      "/workspace": "AI Workspace · STRATIQ",
    };
    document.title = titles[location.pathname] || "STRATIQ — Think Beyond Data.";
  }, [user, location.pathname]);

  if (loading) return <div className="page"><p className="muted">Loading STRATIQ...</p></div>;

  if (!user) return <AuthPage />;

  return (
    <DatasetContext.Provider value={value}>
      <ErrorBoundary>
        <Layout
          datasets={datasets}
          selectedId={selectedId}
          onSelect={(id) => { setSelectedId(id); localStorage.setItem("neurosync_dataset", id); }}
          onRefresh={refreshDatasets}
        >
          <Routes>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/scenarios" element={<ScenarioLabPage />} />
            <Route path="/workspace" element={<WorkspacePage />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </Layout>
      </ErrorBoundary>
    </DatasetContext.Provider>
  );
}
