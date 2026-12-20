import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import type { WorkflowState } from "@/api/types";
import { Boundary } from "@/components/states";
import { Button, PageTitle, Pill } from "@/components/ui";
import { useApp, useProjectId } from "@/context/AppContext";

const SKELETON_DOMAINS = ["CS / AI", "Healthcare / Medicine", "Engineering", "Physics", "Biology", "Economics"];

export default function Workflow() {
  const pid = useProjectId();
  const { project, refreshProjects, toast } = useApp();
  const wf = useApi((s) => api.get<WorkflowState>(`/projects/${pid}/workflow`, s), [pid], pid > 0);
  const [domain, setDomain] = useState(SKELETON_DOMAINS[0]);
  const [rationale, setRationale] = useState("");
  const [confirmed, setConfirmed] = useState(false);

  const advance = useAction(async (key: string) => {
    const next = await api.post<WorkflowState>(`/projects/${pid}/workflow/checkpoints/${key}`, {
      rationale: rationale.trim() || (key === "brief_confirmed" ? `Confirmed domain: ${domain}` : ""),
      artifact_version: 1,
      confirmed,
    });
    wf.setData(next);
    setRationale("");
    setConfirmed(false);
    await refreshProjects();
    toast("Checkpoint recorded in Decision log");
  });

  return (
    <div className="screen">
      <PageTitle
        eyebrow="Human-in-control workflow"
        title="Research Workflow"
        description={project ? `${project.name} · 8 explicit checkpoints. Nothing advances without your confirmation.` : "Select or create a project."}
        actions={<Link className="button button--secondary" to="/decisions">Decision log</Link>}
      />
      <Boundary res={wf}>
        {(data) => {
          const nextCp = data.checkpoints.find((c) => c.status === "available") ?? null;
          return (
            <div style={{ display: "grid", gap: 16 }}>
              <section className="panel">
                <div className="section-head">
                  <div>
                    <h2>Current stage</h2>
                    <p>State: <code>{data.state}</code> (v{data.version})</p>
                  </div>
                  <Pill tone={data.next_checkpoint ? "blue" : "teal"}>
                    {data.next_checkpoint ? `Next: ${data.next_checkpoint}` : "All checkpoints complete"}
                  </Pill>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: 10 }}>
                  {data.checkpoints.map((cp) => (
                    <article
                      key={cp.key}
                      style={{
                        border: "1px solid var(--border)",
                        borderRadius: 10,
                        padding: 12,
                        opacity: cp.status === "locked" ? 0.6 : 1,
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                        <small className="muted">Checkpoint {cp.order}</small>
                        <Pill tone={cp.status === "completed" ? "teal" : cp.status === "available" ? "blue" : "neutral"}>{cp.status}</Pill>
                      </div>
                      <h3 style={{ fontSize: 13, margin: "6px 0 4px" }}>{cp.label}</h3>
                      <p className="muted" style={{ fontSize: 12, margin: 0 }}>{cp.description}</p>
                      {cp.rationale && (
                        <small style={{ display: "block", marginTop: 6 }}>
                          Recorded: “{cp.rationale}”
                        </small>
                      )}
                    </article>
                  ))}
                </div>
              </section>

              {nextCp && (
                <section className="panel">
                  <h2>Checkpoint {nextCp.order}: {nextCp.label}</h2>
                  <p className="muted">{nextCp.description}</p>
                  {nextCp.key === "brief_confirmed" && (
                    <div style={{ margin: "12px 0" }}>
                      <b style={{ display: "block", fontSize: 12, marginBottom: 6 }}>Quick domain selection (walking skeleton)</b>
                      <div className="chip-row">
                        {SKELETON_DOMAINS.map((d) => (
                          <button
                            key={d}
                            type="button"
                            className={`button ${domain === d ? "button--primary" : "button--secondary"}`}
                            onClick={() => setDomain(d)}
                          >
                            {d}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                  <label className="field" style={{ marginTop: 12 }}>
                    <span>Written rationale (required, recorded in Decision log)</span>
                    <textarea
                      value={rationale}
                      onChange={(e) => setRationale(e.target.value)}
                      placeholder={nextCp.key === "brief_confirmed" ? `Why are you choosing ${domain}?` : "Why are you approving this checkpoint?"}
                    />
                  </label>
                  <label style={{ display: "inline-flex", alignItems: "center", gap: 8, marginTop: 8, cursor: "pointer" }}>
                    <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
                    <span>I explicitly approve advancing past Checkpoint {nextCp.order} ({nextCp.label}).</span>
                  </label>
                  {advance.error && <p className="form-error" role="alert">{advance.error}</p>}
                  <div style={{ marginTop: 12 }}>
                    <Button
                      variant="primary"
                      disabled={!confirmed || rationale.trim().length < 5 || advance.busy}
                      onClick={() => void advance.run(nextCp.key)}
                    >
                      Confirm checkpoint
                    </Button>
                  </div>
                </section>
              )}
            </div>
          );
        }}
      </Boundary>
    </div>
  );
}
