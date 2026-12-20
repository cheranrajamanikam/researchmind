import { useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import { Boundary } from "@/components/states";
import { Button, PageTitle, Pill } from "@/components/ui";
import { useApp } from "@/context/AppContext";

interface DiagData {
  app_version: string;
  python: string;
  platform: string;
  db_integrity: { ok: boolean; detail: string };
  migration_head: string | null;
  flags: Record<string, unknown>;
  gemini_key: { configured: boolean; masked: string | null; source: string };
  extras: { package: string; installed: boolean; version: string | null; purpose: string }[];
  recent_jobs: { id: number; job_type: string; state: string; progress: number; error: string }[];
  recent_errors: { id: number; provider: string; model: string; task: string; status: string; error_code: string }[];
}

export default function Diagnostics() {
  const nav = useNavigate();
  const { refreshProjects, selectProject, toast } = useApp();
  const res = useApi((s) => api.get<DiagData>("/system/diagnostics", s), [], true);

  const sample = useAction(async () => {
    const created = await api.post<{ project_id: number; papers_added: number }>("/onboarding/sample-project");
    await refreshProjects();
    selectProject(created.project_id);
    toast(`Created sample project with ${created.papers_added} synthetic papers`);
    nav("/brief");
  });

  const copy = async () => {
    if (!res.data) return;
    await navigator.clipboard.writeText(JSON.stringify(res.data, null, 2));
    toast("Diagnostics JSON copied (secrets redacted)");
  };

  return (
    <div className="screen screen--wide">
      <PageTitle
        eyebrow="Observability & Onboarding"
        title="Diagnostics"
        description="System health, privacy flags, optional extras, migration state, and recent errors (secrets redacted)."
        actions={
          <>
            <Button onClick={() => void sample.run()} disabled={sample.busy}>Create sample project</Button>
            <Button variant="primary" onClick={() => void copy()} disabled={!res.data}>Copy diagnostics</Button>
          </>
        }
      />
      <Boundary res={res}>
        {(d) => (
          <div style={{ display: "grid", gap: 16 }}>
            <section className="panel" style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
              <Pill>v{d.app_version}</Pill>
              <Pill>Python {d.python}</Pill>
              <Pill tone={d.db_integrity.ok ? "teal" : "amber"}>DB: {d.db_integrity.detail}</Pill>
              <Pill tone="blue">Migration: {d.migration_head ?? "unknown"}</Pill>
              <Pill>Gemini key: {d.gemini_key.configured ? `${d.gemini_key.masked} (${d.gemini_key.source})` : "not set"}</Pill>
            </section>
            <section className="panel">
              <h2>Privacy flags</h2>
              <div className="chip-row">
                {Object.entries(d.flags).map(([k, v]) => <Pill key={k} tone={v === true ? "amber" : "teal"}>{k}: {String(v)}</Pill>)}
              </div>
            </section>
            <section className="panel">
              <h2>Optional extras</h2>
              <table className="table">
                <thead><tr><th>Package</th><th>Status</th><th>Purpose</th></tr></thead>
                <tbody>
                  {d.extras.map((e) => (
                    <tr key={e.package}>
                      <td><code>{e.package}</code></td>
                      <td><Pill tone={e.installed ? "teal" : "neutral"}>{e.installed ? `installed (${e.version})` : "missing"}</Pill></td>
                      <td>{e.purpose}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
        )}
      </Boundary>
    </div>
  );
}
