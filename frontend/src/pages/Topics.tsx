import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import { Disclaimer } from "@/components/Analysis";
import { Boundary } from "@/components/states";
import { Banner, Button, EmptyState, PageTitle, Pill } from "@/components/ui";
import { useApp, useProjectId } from "@/context/AppContext";
import { viewerLink } from "@/lib/format";

interface TopicRow {
  id: number;
  title: string;
  framing: string;
  existing_work: string;
  open_gap: string;
  evidence: { paper_id: number; paper_title: string; label: string; page: number; quote: string }[];
  evidence_status: string;
  feasibility: Record<string, string>;
  risks: string[];
  user_scores: Record<string, number>;
  prior_work_summary: { closest_count?: number; receipt_id?: number };
  status: string;
}
interface MatrixData {
  criteria: { id: number; name: string; weight: number }[];
  rows: { topic_id: number; title: string; status: string; evidence_status: string; user_scores: Record<string, number>; user_weighted_total: number | null }[];
  note: string;
}

export default function Topics() {
  const pid = useProjectId();
  const nav = useNavigate();
  const { refreshProjects, toast } = useApp();
  const topicsRes = useApi((s) => api.get<TopicRow[]>(`/projects/${pid}/topics`, s), [pid], pid > 0);
  const matrixRes = useApi((s) => api.get<MatrixData>(`/projects/${pid}/topics/matrix`, s), [pid], pid > 0);

  const [coldMsg, setColdMsg] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [rationale, setRationale] = useState("");
  const [critName, setCritName] = useState("");
  const [critWeight, setCritWeight] = useState(1);

  const gen = useAction(async () => {
    const res = await api.post<{ status: string; message?: string; created_count?: number }>(`/projects/${pid}/topics/generate`);
    if (res.status === "cold_start") {
      setColdMsg(res.message ?? "Upload papers or enable online discovery first.");
      return;
    }
    setColdMsg("");
    topicsRes.reload();
    matrixRes.reload();
    toast(`Generated ${res.created_count ?? 0} topic candidate(s)`);
  });

  const act = useAction(async (id: number, patch: Record<string, unknown>) => {
    await api.patch(`/topics/${id}`, patch);
    topicsRes.reload();
    matrixRes.reload();
  });

  const addCrit = useAction(async () => {
    await api.post(`/projects/${pid}/topics/criteria`, { name: critName.trim(), weight: Number(critWeight) });
    setCritName("");
    matrixRes.reload();
  });

  const priorWork = useAction(async (id: number) => {
    const pw = await api.post<{ closest: unknown[] }>(`/topics/${id}/prior-work`);
    toast(`Prior-work audit found ${pw.closest.length} closest paper(s)`);
    topicsRes.reload();
  });

  const select = useAction(async () => {
    if (!selectedId) return;
    await api.post(`/projects/${pid}/topics/${selectedId}/select`, { rationale: rationale.trim() });
    await refreshProjects();
    topicsRes.reload();
    setSelectedId(null);
    setRationale("");
    toast("Topic selected (Checkpoint 2 recorded)");
    nav("/survey");
  });

  return (
    <div className="screen screen--wide">
      <PageTitle
        eyebrow="Checkpoint 2 · Topic Selection"
        title="Evidence-Backed Topics"
        description="Candidates grounded in your library gaps, contradictions, and optional online discovery. No AI ranking or novelty score."
        actions={<Button variant="primary" onClick={() => void gen.run()} disabled={gen.busy}>{gen.busy ? "Generating…" : "Generate candidates"}</Button>}
      />

      {coldMsg && (
        <Banner tone="review" title="Cannot generate supported topics yet">
          {coldMsg}{" "}
          <Link to="/upload">Upload papers</Link> or <Link to="/settings">enable online discovery</Link>.
        </Banner>
      )}
      {gen.error && <p className="form-error" role="alert">{gen.error}</p>}

      <Boundary
        res={topicsRes}
        empty={(rows) => rows.length === 0 ? (
          <EmptyState
            icon="grid"
            title="No topic candidates yet"
            text="Generate candidates from your library's limitations, contradictions, and Research Brief."
            action={<Button variant="primary" onClick={() => void gen.run()}>Generate candidates</Button>}
          />
        ) : null}
      >
        {(rows) => (
          <div style={{ display: "grid", gap: 16 }}>
            <div style={{ display: "grid", gap: 12 }}>
              {rows.map((t) => (
                <article className="panel" key={t.id} style={{ display: "grid", gap: 8 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}>
                    <div>
                      <div className="chip-row" style={{ marginBottom: 4 }}>
                        <Pill tone={t.status === "selected" ? "teal" : t.status === "pinned" ? "blue" : "neutral"}>{t.status}</Pill>
                        <Pill tone={t.evidence_status === "grounded" ? "teal" : "amber"}>{t.evidence_status}</Pill>
                      </div>
                      <h2 style={{ margin: 0 }}>{t.title}</h2>
                    </div>
                    <Disclaimer />
                  </div>
                  <p style={{ margin: 0 }}>{t.framing}</p>
                  <p className="muted" style={{ margin: 0, fontSize: 12 }}><b>Existing work:</b> {t.existing_work} · <b>Open gap:</b> {t.open_gap}</p>
                  {t.evidence.length > 0 && (
                    <div style={{ display: "grid", gap: 6 }}>
                      {t.evidence.slice(0, 2).map((e, i) => (
                        <div key={i} style={{ fontSize: 12, borderLeft: "2px solid var(--border)", paddingLeft: 8 }}>
                          <blockquote>“{e.quote}”</blockquote>
                          <Link to={viewerLink(e.paper_id, e.page, e.quote)}>{e.label || e.paper_title} · p. {e.page}</Link>
                        </div>
                      ))}
                    </div>
                  )}
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 4 }}>
                    <Button variant={t.status === "selected" ? "secondary" : "primary"} onClick={() => setSelectedId(t.id)}>
                      {t.status === "selected" ? "Re-confirm selection" : "Select this topic"}
                    </Button>
                    <Button onClick={() => void act.run(t.id, { status: t.status === "pinned" ? "candidate" : "pinned" })}>
                      {t.status === "pinned" ? "Unpin" : "Pin"}
                    </Button>
                    <Button onClick={() => void priorWork.run(t.id)} disabled={priorWork.busy}>Run prior-work audit</Button>
                    <Button variant="danger" onClick={() => void act.run(t.id, { status: "rejected", rejection_reason: "Rejected by user" })}>Reject</Button>
                  </div>
                </article>
              ))}
            </div>

            {selectedId && (
              <section className="panel">
                <h3>Confirm Topic Selection (Checkpoint 2)</h3>
                <label className="field">
                  <span>Written rationale (required, recorded in Decision log)</span>
                  <textarea value={rationale} onChange={(e) => setRationale(e.target.value)} placeholder="Why are you choosing this research topic?" />
                </label>
                {select.error && <p className="form-error" role="alert">{select.error}</p>}
                <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                  <Button variant="primary" disabled={rationale.trim().length < 5 || select.busy} onClick={() => void select.run()}>
                    Record Checkpoint 2 &amp; continue
                  </Button>
                  <Button onClick={() => setSelectedId(null)}>Cancel</Button>
                </div>
              </section>
            )}

            <section className="panel">
              <h2>User-weighted comparison matrix</h2>
              <p className="muted" style={{ fontSize: 12 }}>Only criteria and weights you define are used. No AI score is generated.</p>
              <div className="input-action" style={{ maxWidth: 460, marginBottom: 12 }}>
                <input value={critName} onChange={(e) => setCritName(e.target.value)} placeholder="Add criterion (e.g. Data access)" />
                <input type="number" min={0} max={10} step={0.5} value={critWeight} onChange={(e) => setCritWeight(Number(e.target.value))} style={{ width: 80 }} aria-label="Weight" />
                <Button onClick={() => void addCrit.run()} disabled={!critName.trim() || addCrit.busy}>Add</Button>
              </div>
              {matrixRes.data && matrixRes.data.criteria.length > 0 && (
                <div style={{ overflowX: "auto" }}>
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Topic</th>
                        {matrixRes.data.criteria.map((c) => <th key={c.id}>{c.name} (w={c.weight})</th>)}
                        <th>Your weighted total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {matrixRes.data.rows.map((r) => (
                        <tr key={r.topic_id}>
                          <td>{r.title}</td>
                          {matrixRes.data!.criteria.map((c) => (
                            <td key={c.id}>
                              <input
                                type="number" min={0} max={5} step={1} style={{ width: 56 }}
                                aria-label={`${r.title} score for ${c.name}`}
                                value={r.user_scores[String(c.id)] ?? 0}
                                onChange={(e) => void act.run(r.topic_id, { user_scores: { ...r.user_scores, [String(c.id)]: Number(e.target.value) } })}
                              />
                            </td>
                          ))}
                          <td><b>{r.user_weighted_total ?? "—"}</b></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        )}
      </Boundary>
    </div>
  );
}
