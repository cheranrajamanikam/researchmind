import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import type { QueueJob } from "@/api/types";
import { Icon } from "@/components/Icon";
import { IconButton, Pill } from "@/components/ui";
import { useApp } from "@/context/AppContext";
import { initials } from "@/lib/format";

function JobsTray({ projectId, onClose }: { projectId: number | null; onClose: () => void }) {
  const [queueJobs, setQueueJobs] = useState<QueueJob[]>([]);
  const [error, setError] = useState("");
  const load = () => {
    const q = projectId ? `?project_id=${projectId}&limit=20` : "?limit=20";
    api.get<QueueJob[]>(`/jobs/queue${q}`).then((rows) => { setQueueJobs(rows); setError(""); }).catch((e) => setError((e as Error).message));
  };
  useEffect(() => {
    load();
    const id = window.setInterval(load, 3000);
    return () => window.clearInterval(id);
  }, [projectId]); // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (jobId: number, op: "cancel" | "resume") => {
    try { await api.post(`/jobs/${jobId}/${op}`); load(); } catch (e) { setError((e as Error).message); }
  };

  return (
    <div className="project-menu project-menu--right" role="dialog" aria-label="Background jobs" style={{ width: 340, padding: 12, maxHeight: 380, overflowY: "auto" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <b>Background jobs</b>
        <button type="button" className="link-button" onClick={onClose}>Close</button>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {queueJobs.length === 0 && <p className="muted" style={{ fontSize: 12 }}>No background jobs queued yet.</p>}
      {queueJobs.map((j) => (
        <div key={j.id} style={{ borderTop: "1px solid var(--border)", padding: "8px 0" }}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
            <b style={{ fontSize: 12 }}>{j.title || j.job_type}</b>
            <Pill tone={j.state === "succeeded" ? "teal" : j.state === "failed" ? "amber" : "blue"}>{j.state}</Pill>
          </div>
          <small className="muted" style={{ display: "block" }}>{j.stage}{j.detail ? ` · ${j.detail}` : ""} ({j.progress}%)</small>
          {j.error && <small style={{ color: "var(--danger)", display: "block" }}>{j.error}</small>}
          <div style={{ display: "flex", gap: 8, marginTop: 4 }}>
            {(j.state === "queued" || j.state === "running") && (
              <button type="button" className="link-button" onClick={() => void act(j.id, "cancel")}>Cancel</button>
            )}
            {(j.state === "failed" || j.state === "cancelled") && (
              <button type="button" className="link-button" onClick={() => void act(j.id, "resume")}>Resume</button>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

export function Topbar() {
  const nav = useNavigate();
  const { settings, project, projectId, dark, toggleTheme, copilotOpen, setCopilotOpen, evidenceOpen, setEvidenceOpen, userName, signOut, activeJobs } = useApp();
  const [menu, setMenu] = useState(false);
  const [jobsOpen, setJobsOpen] = useState(false);
  const online = settings?.online_discovery === true;
  const cloud = settings?.cloud_enabled === true && !project?.local_only;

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
    <header className="topbar">
      <button type="button" className="global-search" onClick={() => nav("/search")}>
        <Icon name="search" size={16} /><span>Search papers, evidence, threads…</span><kbd>Ctrl K</kbd>
      </button>
      <div className="topbar__actions">
        <div style={{ position: "relative" }}>
          <button type="button" className="mode-indicator" onClick={() => { setJobsOpen((o) => !o); setMenu(false); }} aria-label="Open jobs tray">
            {activeJobs > 0 ? <><span className="spinner" />{activeJobs} processing</> : <>Jobs</>}
          </button>
          {jobsOpen && <JobsTray projectId={projectId} onClose={() => setJobsOpen(false)} />}
        </div>
        {cloud && (
          <button type="button" className="mode-indicator online" onClick={() => nav("/settings")} role="status">
            <i />Cloud LLM active
          </button>
        )}
        <span className={`mode-indicator ${online ? "online" : ""}`} role="status">
          <i />{online ? "Online discovery active" : "Local mode"}
        </span>
        <IconButton icon={dark ? "sun" : "moon"} label={dark ? "Switch to light theme" : "Switch to dark theme"} onClick={toggleTheme} />
        <IconButton icon="thread" label={copilotOpen ? "Close copilot" : "Open copilot"} onClick={() => { setCopilotOpen(!copilotOpen); setEvidenceOpen(false); }} />
        <IconButton icon="archive" label={evidenceOpen ? "Close evidence panel" : "Open evidence panel"} onClick={() => { setEvidenceOpen(!evidenceOpen); setCopilotOpen(false); }} />
        <div style={{ position: "relative" }}>
          <button type="button" className="avatar" aria-haspopup="menu" aria-expanded={menu} aria-label="Account menu" onClick={() => { setMenu((m) => !m); setJobsOpen(false); }}>
            {initials(userName || "Me")}
          </button>
          {menu && (
            <div className="project-menu project-menu--right" role="menu" onKeyDown={(e) => { if (e.key === "Escape") setMenu(false); }}>
              <div className="project-menu__label">{userName || "Local user"}</div>
              <button type="button" role="menuitem" onClick={() => { setMenu(false); nav("/settings"); }}><Icon name="settings" size={14} /><span>Settings</span></button>
              <button type="button" role="menuitem" onClick={() => { setMenu(false); signOut(); }}><Icon name="close" size={14} /><span>Lock workspace</span></button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
