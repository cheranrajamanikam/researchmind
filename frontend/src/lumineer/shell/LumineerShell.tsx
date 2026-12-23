import { useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Bell,
  BookOpen,
  ChevronDown,
  FileSearch,
  GitBranch,
  Home,
  Lightbulb,
  Menu,
  Moon,
  Settings,
  Sun,
  Wifi,
  Archive,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { EvidenceProvider } from "@/context/EvidenceContext";
import { CopilotDrawer, EvidenceDrawer } from "@/layout/Drawers";
import { initials } from "@/lib/format";
import { NAV_GROUPS, isActive } from "@/routes";
import { LumineerLogo } from "../components/LumineerLogo";

const PILL_TABS = [
  { label: "Overview", path: "/dashboard", icon: Home },
  { label: "Library", path: "/papers", icon: BookOpen },
  { label: "Workflow", path: "/workflow", icon: GitBranch },
  { label: "Evidence", path: "/extraction", icon: FileSearch },
  { label: "Insights", path: "/gaps", icon: Lightbulb },
];

export default function LumineerShell() {
  const { pathname } = useLocation();
  const nav = useNavigate();
  const {
    project,
    projects,
    selectProject,
    settings,
    jobs,
    activeJobs,
    dark,
    toggleTheme,
    userName,
    signOut,
    copilotOpen,
    setCopilotOpen,
    evidenceOpen,
    setEvidenceOpen,
    toasts,
  } = useApp();
  const [menuOpen, setMenuOpen] = useState(false);
  const [bellOpen, setBellOpen] = useState(false);
  const [acctOpen, setAcctOpen] = useState(false);

  const online = settings?.online_discovery === true;
  const cloudActive = settings?.cloud_enabled === true && !project?.local_only;
  const failedJobs = jobs.filter((j) => j.job_state === "failed");

  useEffect(() => {
    document.getElementById("main")?.scrollTo?.({ top: 0 });
    window.scrollTo?.({ top: 0 });
  }, [pathname]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        nav("/search");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [nav]);

  return (
    <EvidenceProvider>
      <div className="lm-shell lm-paper-grain">
        <a className="skip-link" href="#main">Skip to content</a>
        <span className="lm-sr-only" aria-live="polite">
          {activeJobs > 0 ? `${activeJobs} background job${activeJobs === 1 ? "" : "s"} active` : "No background jobs active"}
        </span>

        <header className="lm-shell-header lm-glass">
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <button type="button" onClick={() => nav("/dashboard")} style={{ background: "none", border: 0, cursor: "pointer", padding: 0, display: "inline-flex", alignItems: "center", lineHeight: 1 }}>
              <LumineerLogo size={28} />
            </button>
            {projects.length > 0 && (
              <select
                aria-label="Active project"
                value={project?.id ?? ""}
                onChange={(e) => selectProject(Number(e.target.value))}
                className="lm-input"
                style={{ minHeight: 34, width: "auto", maxWidth: 160, padding: "0 10px", fontSize: 13, lineHeight: 1, borderRadius: 999 }}
              >
                {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            )}
          </div>

          <nav className="lm-tab-bar" aria-label="Primary">
            {PILL_TABS.map(({ label, path, icon: TabIcon }) => {
              const active = path === "/dashboard" ? (pathname === "/" || pathname === "/dashboard") : isActive(path, pathname);
              return (
                <button
                  key={path}
                  type="button"
                  className={`lm-tab ${active ? "active" : ""}`}
                  aria-current={active ? "page" : undefined}
                  onClick={() => nav(path)}
                >
                  <TabIcon size={16} aria-hidden="true" />
                  <span>{label}</span>
                </button>
              );
            })}
          </nav>

          <div style={{ display: "flex", alignItems: "center", gap: 6, position: "relative" }}>
            <span className="lm-pill" style={{ fontSize: 14, padding: "4px 10px" }} role="status">
              {online ? <Wifi size={14} aria-hidden="true" /> : <Archive size={14} aria-hidden="true" />}
              {online ? "Online" : "Local mode"}
            </span>

            <div style={{ position: "relative" }}>
              <button
                type="button"
                className="lm-btn lm-btn--ghost"
                style={{ minHeight: 34, padding: "5px 10px", fontSize: 14 }}
                aria-expanded={menuOpen}
                onClick={() => { setMenuOpen((v) => !v); setBellOpen(false); setAcctOpen(false); }}
              >
                <Menu size={16} aria-hidden="true" />
                <span>Pages</span>
                <ChevronDown size={14} aria-hidden="true" />
              </button>
              {menuOpen && (
                <div className="lm-popover" role="menu">
                  {NAV_GROUPS.map((g) => (
                    <div key={g.label} style={{ marginBottom: 10 }}>
                      <b style={{ display: "block", fontSize: 14, color: "var(--lm-ink-72)", marginBottom: 4 }}>{g.label}</b>
                      {g.items.map((it) => (
                        <button
                          key={it.id}
                          type="button"
                          role="menuitem"
                          onClick={() => { setMenuOpen(false); nav(it.path); }}
                          style={{
                            display: "block", width: "100%", textAlign: "left", background: "none", border: 0,
                            padding: "6px 8px", borderRadius: 10, cursor: "pointer", fontSize: 15, color: "var(--lm-ink)",
                          }}
                        >
                          {it.label}
                        </button>
                      ))}
                    </div>
                  ))}
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => { setMenuOpen(false); nav("/landing"); }}
                    style={{ display: "block", width: "100%", textAlign: "left", background: "none", border: 0, padding: "6px 8px", borderRadius: 10, cursor: "pointer", fontSize: 15, color: "var(--lm-primary)", fontWeight: 700 }}
                  >
                    Landing page preview
                  </button>
                </div>
              )}
            </div>

            <div style={{ position: "relative" }}>
              <button
                type="button"
                className="lm-btn lm-btn--ghost"
                style={{ minHeight: 38, padding: "6px 10px" }}
                aria-label="Notifications"
                aria-expanded={bellOpen}
                onClick={() => { setBellOpen((v) => !v); setMenuOpen(false); setAcctOpen(false); }}
              >
                <Bell size={18} aria-hidden="true" />
                {(activeJobs > 0 || failedJobs.length > 0) && <span className="lm-dot" />}
              </button>
              {bellOpen && (
                <div className="lm-popover" role="dialog" aria-label="Jobs and alerts">
                  <b style={{ display: "block", fontSize: 15, marginBottom: 8 }}>Activity ({activeJobs} active)</b>
                  {jobs.length === 0 && <p style={{ margin: 0, fontSize: 14, color: "var(--lm-ink-72)" }}>No recent jobs.</p>}
                  {jobs.slice(0, 6).map((j) => (
                    <div key={j.id} style={{ borderTop: "1px solid var(--lm-border)", padding: "8px 0", fontSize: 14 }}>
                      <b>{j.title}</b>
                      <div style={{ color: "var(--lm-ink-72)" }}>{j.stage} · {j.progress}%</div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <button type="button" className="lm-btn lm-btn--ghost" style={{ minHeight: 38, padding: "6px 10px" }} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} onClick={toggleTheme}>
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <button type="button" className="lm-btn lm-btn--ghost" style={{ minHeight: 38, padding: "6px 10px" }} aria-label="Settings" onClick={() => nav("/settings")}>
              <Settings size={18} />
            </button>

            <div style={{ position: "relative" }}>
              <button
                type="button"
                className="lm-pill"
                style={{ cursor: "pointer", padding: "6px 12px" }}
                aria-label={`${initials(userName || "Me")} account menu`}
                aria-expanded={acctOpen}
                onClick={() => { setAcctOpen((v) => !v); setMenuOpen(false); setBellOpen(false); }}
              >
                {initials(userName || "Me")}
              </button>
              {acctOpen && (
                <div className="lm-popover" role="menu" style={{ minWidth: 190 }}>
                  <div style={{ padding: "4px 8px 8px", fontSize: 14, color: "var(--lm-ink-72)" }}>{userName || "Local user"}</div>
                  <button type="button" role="menuitem" className="lm-btn lm-btn--ghost" style={{ width: "100%", justifyContent: "flex-start" }} onClick={() => { setAcctOpen(false); nav("/settings"); }}>Settings</button>
                  <button type="button" role="menuitem" className="lm-btn lm-btn--ghost" style={{ width: "100%", justifyContent: "flex-start" }} onClick={() => { setAcctOpen(false); signOut(); }}>Lock workspace</button>
                </div>
              )}
            </div>
          </div>
        </header>

        {cloudActive && (
          <div role="status" className="lm-glass" style={{ width: "min(1380px, calc(100% - 32px))", margin: "12px auto 0", padding: "10px 18px", borderRadius: 16, display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 15 }}>
            <span><b>Cloud LLM active:</b> paper excerpts may be sent to Google when cloud tasks run.</span>
            <Link to="/settings" style={{ color: "var(--lm-primary)", fontWeight: 700 }}>Manage privacy</Link>
          </div>
        )}

        <main id="main" tabIndex={-1} style={{ width: "min(1380px, calc(100% - 32px))", margin: "0 auto", padding: "24px 0 64px" }}>
          {project || pathname.startsWith("/projects") || pathname === "/settings" || pathname === "/diagnostics" ? (
            <Outlet />
          ) : (
            <div className="lm-card" style={{ textAlign: "center", padding: 48 }}>
              <h1 style={{ margin: "0 0 8px", fontSize: 32 }}>Create your first project</h1>
              <p style={{ margin: "0 auto 20px", maxWidth: 460, color: "var(--lm-ink-72)" }}>
                Projects keep your papers, Research Brief, threads, decisions, and manuscript together.
              </p>
              <Link className="lm-btn lm-btn--primary" to="/projects?new=1">New project</Link>
            </div>
          )}
        </main>

        {evidenceOpen && <EvidenceDrawer />}
        {copilotOpen && <CopilotDrawer />}
        {toasts.length > 0 && (
          <div className="toast-stack" aria-live="polite">
            {toasts.map((t) => (
              <div key={t.id} className="lm-pill" role={t.kind === "error" ? "alert" : "status"} style={{ background: "var(--lm-surface-solid)", boxShadow: "var(--lm-shadow)" }}>
                {t.message}
              </div>
            ))}
          </div>
        )}
      </div>
    </EvidenceProvider>
  );
}
