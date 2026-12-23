import { lazy, Suspense, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Check, Compass, FileText, Play, Sparkles, Upload, X } from "lucide-react";
import { api } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import type { Overview, WorkflowState } from "@/api/types";
import { useApp, useProjectId } from "@/context/AppContext";
import { useEvidencePanel } from "@/context/EvidenceContext";
import { LumineerErrorBoundary } from "../components/LumineerErrorBoundary";
import { LmEmpty, LmError, LmLoading } from "../components/States";
import { TiltCard } from "../components/TiltCard";
import { useWebGLSupport } from "../hooks/useWebGLSupport";
import type { Graph3DEdge } from "../three/Graph3D";

const Graph3D = lazy(() => import("../three/Graph3D"));

interface GraphPayload {
  nodes: { id: string; label: string; kind: string; paper_id?: number; in_corpus_citations: number }[];
  edges: { id: number; source: string; target: string; relation: string; paper_id: number | null; page: number | null; quote: string }[];
  clusters: { id: number; label: string }[];
  seminal: { id: string }[];
}

const STAGE_ROUTE: Record<string, string> = {
  draft_brief: "/brief",
  brief_confirmed: "/topics",
  topic_selected: "/survey",
  search_plan_approved: "/survey",
  screening_complete: "/survey",
  corpus_frozen: "/extraction",
  extraction_reviewed: "/survey",
  outline_approved: "/survey",
  survey_accepted: "/manuscript",
};

const DISMISS_KEY = "lm_dismissed_suggestions";

function readDismissed(): string[] {
  try {
    return JSON.parse(localStorage.getItem(DISMISS_KEY) || "[]") as string[];
  } catch {
    return [];
  }
}

export default function Dashboard() {
  const pid = useProjectId();
  const nav = useNavigate();
  const { project, dark, reduceMotion, activeJobs, setCopilotOpen, setEvidenceOpen, toast } = useApp();
  const { setItems } = useEvidencePanel();
  const webgl = useWebGLSupport();

  const overview = useApi((s) => api.get<Overview>(`/projects/${pid}/overview`, s), [pid], pid > 0);
  const wf = useApi((s) => api.get<WorkflowState>(`/projects/${pid}/workflow`, s), [pid], pid > 0);
  const graph = useApi((s) => api.get<GraphPayload>(`/projects/${pid}/graph`, s), [pid], pid > 0);
  const [dismissed, setDismissed] = useState<string[]>(readDismissed);
  const [acceptedKeys, setAcceptedKeys] = useState<string[]>([]);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  const acceptSuggestion = useAction(async (key: string, title: string, rationale: string) => {
    await api.post(`/projects/${pid}/decisions`, { title, rationale, evidence: [] });
    setAcceptedKeys((a) => [...a, key]);
    toast("Recorded in Decision Log");
  });

  const dismissSuggestion = (key: string) => {
    const next = [...new Set([...dismissed, key])];
    setDismissed(next);
    try { localStorage.setItem(DISMISS_KEY, JSON.stringify(next)); } catch { /* ignore */ }
  };

  const o = overview.data;
  const completedCheckpoints = wf.data ? wf.data.checkpoints.filter((c) => c.status === "completed").length : 0;
  const totalCheckpoints = wf.data ? wf.data.checkpoints.length : 8;
  const stagePct = Math.round((completedCheckpoints / Math.max(totalCheckpoints, 1)) * 100);
  const nextStageRoute = STAGE_ROUTE[wf.data?.state ?? "draft_brief"] ?? "/workflow";

  const verifiedCount = o ? (o.extraction_health.agree + o.extraction_health.confirmed) : 0;
  const flaggedCount = o ? o.extraction_health.verify : 0;
  const coverageDenom = verifiedCount + flaggedCount;
  const coverageRatio = coverageDenom > 0 ? Math.round((verifiedCount / coverageDenom) * 100) : 0;

  const activitySeries = useMemo(() => {
    if (!o) return [];
    const pts = [
      { label: "Papers", value: o.stats.papers },
      { label: "Pages", value: Math.min(o.stats.pages, 999) },
      { label: "Extracted", value: o.stats.fields_extracted },
      { label: "Verified", value: verifiedCount },
      { label: "Gaps", value: o.gaps.length },
      { label: "Active", value: activeJobs },
    ];
    return pts;
  }, [o, verifiedCount, activeJobs]);

  const suggestions = useMemo(() => {
    if (!o) return [];
    const rows: { key: string; title: string; detail: string; to: string }[] = [];
    if (o.stats.papers === 0) {
      rows.push({ key: "upload", title: "Upload initial papers", detail: "Add PDFs so search, extraction, and graphing can run locally.", to: "/upload" });
    }
    if (o.extraction_health.verify > 0) {
      rows.push({ key: "verify", title: `Review ${o.extraction_health.verify} flagged field(s)`, detail: "Confirm or edit fields where extraction passes disagreed.", to: "/extraction" });
    }
    if (o.contradiction_total > 0) {
      rows.push({ key: "contradictions", title: `Inspect ${o.contradiction_total} candidate conflict(s)`, detail: "Compare reported settings across papers before writing.", to: "/contradictions" });
    }
    if (completedCheckpoints < totalCheckpoints && wf.data?.next_checkpoint) {
      rows.push({ key: `cp-${wf.data.next_checkpoint}`, title: `Advance checkpoint: ${wf.data.next_checkpoint}`, detail: "Requires your written rationale in the Decision Log.", to: nextStageRoute });
    }
    return rows.filter((r) => !dismissed.includes(r.key));
  }, [o, dismissed, completedCheckpoints, totalCheckpoints, wf.data, nextStageRoute]);

  const onSelectEdge = (e: Graph3DEdge) => {
    if (e.quote && e.paper_id) {
      setItems([{ paper_id: e.paper_id, paper_title: e.relation || "Citation", authors: "", year: null, page: e.page ?? 1, quote: e.quote }]);
      setEvidenceOpen(true);
    }
  };

  if (overview.error && !o) {
    return (
      <div className="lm-card">
        <LmError message={overview.error.message} offline={overview.error.status === 0} onRetry={overview.reload} />
      </div>
    );
  }

  if (!o) {
    return <div className="lm-card"><LmLoading label="Loading research overview…" /></div>;
  }

  return (
    <div style={{ display: "grid", gap: 22 }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", flexWrap: "wrap", gap: 16 }}>
        <div>
          <h1 style={{ margin: 0, fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.025em", fontSize: "clamp(34px, 4vw, 48px)", lineHeight: 1.08 }}>Research overview</h1>
          <p style={{ margin: "6px 0 0", fontFamily: "var(--font-sans)", fontSize: 15, color: "var(--lm-ink-72)" }}>
            {project?.name ?? o.project.name} · {o.privacy.online_discovery ? "Online discovery enabled" : "Local library only"}
          </p>
        </div>
        <div className="lm-glass" style={{ padding: 5, borderRadius: 999, display: "inline-flex", gap: 6 }}>
          <button type="button" className="lm-btn lm-btn--primary" style={{ minHeight: 38, padding: "0 18px", fontSize: 14 }} onClick={() => nav(nextStageRoute)}>
            <Play size={15} aria-hidden="true" />
            Run next stage
          </button>
          <button type="button" className="lm-btn lm-btn--ghost" style={{ minHeight: 38, padding: "0 18px", fontSize: 14 }} onClick={() => nav("/upload")}>
            <Upload size={15} aria-hidden="true" />
            Add papers
          </button>
        </div>
      </header>

      <div className="lm-bento">
        {/* Card 1: Today's overview */}
        <div className="lm-span-4">
          <LumineerErrorBoundary label="Today's overview">
            <TiltCard className={activeJobs > 0 ? "lm-pulse" : ""}>
              <h2 className="lm-card-title" style={{ margin: "0 0 14px" }}>Today’s overview</h2>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 18 }}>
                {[
                  ["Papers", o.stats.papers],
                  ["Extracted", o.stats.fields_extracted],
                  ["Flagged", flaggedCount],
                  ["Jobs in flight", activeJobs],
                ].map(([label, val]) => (
                  <div key={String(label)} className="lm-glass" style={{ borderRadius: 14, padding: 12 }}>
                    <span style={{ display: "block", fontSize: 13, color: "var(--lm-ink-72)" }}>{label}</span>
                    <strong className="lm-tabular" style={{ fontFamily: "var(--font-sans)", fontSize: 28, fontWeight: 600, letterSpacing: "-0.02em", lineHeight: 1.15 }}>{val}</strong>
                  </div>
                ))}
              </div>
              <button type="button" className="lm-btn lm-btn--primary" style={{ width: "100%" }} onClick={() => setCopilotOpen(true)}>
                <Sparkles size={17} aria-hidden="true" />
                Suggest next step
              </button>
            </TiltCard>
          </LumineerErrorBoundary>
        </div>

        {/* Card 2: Evidence coverage semicircular gauge */}
        <div className="lm-span-3">
          <LumineerErrorBoundary label="Evidence coverage">
            <TiltCard>
              <h2 className="lm-card-title" style={{ margin: "0 0 6px" }}>Evidence coverage</h2>
              <div style={{ textAlign: "center", paddingTop: 6 }}>
                <svg viewBox="0 0 220 120" role="img" aria-label={`Evidence coverage ${coverageRatio}%`} style={{ width: "100%", maxWidth: 210, height: "auto" }}>
                  <path d="M 20 105 A 90 90 0 0 1 200 105" fill="none" stroke="var(--lm-soft)" strokeWidth="18" strokeLinecap="round" />
                  <path
                    d="M 20 105 A 90 90 0 0 1 200 105"
                    fill="none"
                    stroke="var(--lm-primary)"
                    strokeWidth="18"
                    strokeLinecap="round"
                    strokeDasharray="283"
                    strokeDashoffset={283 - (283 * coverageRatio) / 100}
                  />
                  <text x="110" y="92" textAnchor="middle" fontSize="34" fontWeight="600" fill="var(--lm-ink)" style={{ fontFamily: "var(--font-sans)", fontVariantNumeric: "tabular-nums" }}>
                    {coverageDenom > 0 ? `${coverageRatio}%` : "—"}
                  </text>
                </svg>
                <div className="lm-tabular" style={{ fontSize: 14, color: "var(--lm-ink-72)" }}>
                  {verifiedCount} verified / {coverageDenom} reviewed
                </div>
                <div className="lm-mono" style={{ fontSize: 12, color: "var(--lm-ink-56)", marginTop: 4 }}>Analytical estimate, not proof</div>
                <Link to="/extraction" style={{ display: "inline-block", marginTop: 8, fontSize: 13, color: "var(--lm-primary)", fontWeight: 600 }}>
                  How this was computed
                </Link>
              </div>
            </TiltCard>
          </LumineerErrorBoundary>
        </div>

        {/* Card 3: Activity over time */}
        <div className="lm-span-5">
          <LumineerErrorBoundary label="Activity overview">
            <TiltCard>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                <h2 className="lm-card-title" style={{ margin: 0 }}>Activity snapshot</h2>
                <span className="lm-pill lm-mono lm-tabular" style={{ fontSize: 12 }}>{o.stats.papers} papers</span>
              </div>
              <svg viewBox="0 0 420 150" role="img" aria-label="Library activity chart" style={{ width: "100%", height: "auto", display: "block" }}>
                {(() => {
                  const maxV = Math.max(1, ...activitySeries.map((p) => p.value));
                  const coords = activitySeries.map((p, i) => ({
                    ...p,
                    x: 34 + (i * 350) / Math.max(activitySeries.length - 1, 1),
                    y: 112 - (p.value / maxV) * 82,
                  }));
                  const d = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x} ${c.y}`).join(" ");
                  return (
                    <>
                      <path d={d} fill="none" stroke="var(--lm-primary)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
                      {coords.map((c, i) => (
                        <g key={c.label} onMouseEnter={() => setHoverIdx(i)} onMouseLeave={() => setHoverIdx(null)} style={{ cursor: "pointer" }}>
                          <circle cx={c.x} cy={c.y} r={hoverIdx === i ? 8 : 5} fill="var(--lm-primary)" />
                          <text x={c.x} y={138} textAnchor="middle" fontSize="12" fill="var(--lm-ink-72)" style={{ fontFamily: "var(--font-mono)", fontVariantNumeric: "tabular-nums" }}>{c.label}</text>
                        </g>
                      ))}
                    </>
                  );
                })()}
              </svg>
              {hoverIdx !== null && activitySeries[hoverIdx] && (
                <div className="lm-mono lm-tabular" style={{ fontSize: 12, color: "var(--lm-ink-72)", textAlign: "right" }}>
                  {activitySeries[hoverIdx].label}: <b>{activitySeries[hoverIdx].value}</b>
                </div>
              )}
            </TiltCard>
          </LumineerErrorBoundary>
        </div>

        {/* Hero Card 4: Live literature map */}
        <div className="lm-span-7">
          <LumineerErrorBoundary label="Live literature map">
            <TiltCard glow maxDeg={3}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12, flexWrap: "wrap", gap: 8 }}>
                <h2 className="lm-card-title" style={{ margin: 0, display: "inline-flex", alignItems: "center", gap: 8 }}><Compass size={18} aria-hidden="true" />Live literature map</h2>
                <Link className="lm-btn" style={{ minHeight: 34, padding: "0 14px", fontSize: 13 }} to="/graph">Open full graph</Link>
              </div>
              {(!graph.data || graph.data.nodes.length === 0) ? (
                <LmEmpty
                  title="No graph built yet"
                  text="Add papers and rebuild the literature graph to explore citations, clusters, and verbatim edge evidence."
                  action={<Link className="lm-btn lm-btn--primary" to="/graph">Build graph</Link>}
                />
              ) : (
                <div style={{ position: "relative", minHeight: 280 }}>
                  {webgl && !reduceMotion ? (
                    <Suspense fallback={<LmLoading label="Loading 3D map…" />}>
                      <Graph3D
                        nodes={graph.data.nodes.map((n) => ({ id: n.id, label: n.label, kind: n.kind, citations: n.in_corpus_citations }))}
                        edges={graph.data.edges}
                        dark={dark}
                        reduceMotion={reduceMotion}
                        onSelectEdge={onSelectEdge}
                        height={280}
                      />
                    </Suspense>
                  ) : (
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 10, padding: "20px 0" }}>
                      {graph.data.edges.slice(0, 8).map((e) => (
                        <button key={e.id} type="button" className="lm-btn lm-mono" style={{ minHeight: 34, fontSize: 12 }} onClick={() => onSelectEdge(e)}>
                          {e.relation} · p.{e.page ?? 1}
                        </button>
                      ))}
                    </div>
                  )}
                  <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 10 }}>
                    <span className="lm-pill lm-mono lm-tabular" style={{ fontSize: 12 }}>Clusters: {graph.data.clusters.length}</span>
                    <span className="lm-pill lm-mono lm-tabular" style={{ fontSize: 12 }}>Seminal: {graph.data.seminal.length}</span>
                    <span className="lm-pill lm-mono lm-tabular" style={{ fontSize: 12 }}>Gaps: {o.gaps.length}</span>
                    <span className="lm-mono" style={{ fontSize: 12, color: "var(--lm-ink-56)", alignSelf: "center" }}>Analytical estimate, not proof</span>
                  </div>
                </div>
              )}
            </TiltCard>
          </LumineerErrorBoundary>
        </div>

        {/* Right column stacked: Stage progress + Evidence balance */}
        <div className="lm-span-5" style={{ display: "grid", gap: 18 }}>
          <LumineerErrorBoundary label="Stage progress">
            <TiltCard>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                <h2 className="lm-card-title" style={{ margin: 0 }}>Stage progress</h2>
                <strong className="lm-tabular" style={{ fontFamily: "var(--font-sans)", fontSize: 24, fontWeight: 600 }}>{completedCheckpoints}/{totalCheckpoints}</strong>
              </div>
              <div role="progressbar" aria-label="Workflow stage progress" aria-valuenow={stagePct} aria-valuemin={0} aria-valuemax={100} style={{ height: 14, borderRadius: 999, background: "var(--lm-soft)", overflow: "hidden", margin: "14px 0 8px" }}>
                <div style={{ width: `${stagePct}%`, height: "100%", background: "var(--lm-primary)", borderRadius: 999, transition: "width 420ms ease" }} />
              </div>
              <p style={{ margin: 0, fontSize: 14, color: "var(--lm-ink-72)" }}>
                Current state: <code className="lm-mono" style={{ fontSize: 12 }}>{wf.data?.state ?? "draft_brief"}</code> · Checkpoint gates require explicit approval.
              </p>
            </TiltCard>
          </LumineerErrorBoundary>

          <LumineerErrorBoundary label="Evidence balance">
            <TiltCard>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                <h2 className="lm-card-title" style={{ margin: 0 }}>Evidence balance</h2>
                <span className="lm-mono lm-tabular" style={{ fontSize: 12, color: "var(--lm-ink-72)" }}>{verifiedCount} vs {flaggedCount} flagged</span>
              </div>
              <div style={{ height: 20, borderRadius: 999, background: "var(--lm-soft)", overflow: "hidden", display: "flex", margin: "14px 0 8px" }}>
                <div style={{ width: `${coverageRatio}%`, background: "var(--lm-primary)", height: "100%" }} />
              </div>
              <div className="lm-tabular" style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span>Verified: <b>{verifiedCount}</b></span>
                <Link to="/extraction" style={{ color: "var(--lm-primary)", fontWeight: 600 }}>Inspect {flaggedCount} flagged</Link>
              </div>
            </TiltCard>
          </LumineerErrorBoundary>
        </div>

        {/* Suggested next steps (AI suggestion rows with Accept / Dismiss) */}
        <div className="lm-span-12">
          <LumineerErrorBoundary label="Suggested next steps">
            <div className="lm-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, flexWrap: "wrap", gap: 8 }}>
                <h2 className="lm-card-title" style={{ margin: 0 }}>Suggested next steps</h2>
                <span className="lm-pill lm-eyebrow"><FileText size={13} aria-hidden="true" /> AI suggestion · human decides</span>
              </div>
              {suggestions.length === 0 ? (
                <LmEmpty title="Nothing waiting right now" text="All visible checks are clear for this project. Continue writing or run an evaluation." />
              ) : (
                <div style={{ display: "grid", gap: 10 }}>
                  {suggestions.map((s) => {
                    const done = acceptedKeys.includes(s.key);
                    return (
                      <div
                        key={s.key}
                        className="lm-glass"
                        style={{
                          borderRadius: 16,
                          padding: "14px 18px",
                          borderLeft: "5px solid var(--lm-primary)",
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: 14,
                          flexWrap: "wrap",
                        }}
                      >
                        <div>
                          <b style={{ fontFamily: "var(--font-sans)", fontSize: 15, fontWeight: 600 }}>{s.title}</b>
                          <p style={{ margin: "2px 0 0", fontFamily: "var(--font-sans)", fontSize: 14, color: "var(--lm-ink-72)" }}>{s.detail}</p>
                        </div>
                        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                          {done ? (
                            <span className="lm-pill"><Check size={14} aria-hidden="true" /> Logged</span>
                          ) : (
                            <>
                              <button
                                type="button"
                                className="lm-btn lm-btn--primary"
                                style={{ minHeight: 38, padding: "6px 14px", fontSize: 14 }}
                                disabled={acceptSuggestion.busy}
                                onClick={() => void acceptSuggestion.run(s.key, s.title, s.detail)}
                              >
                                Accept
                              </button>
                              <button
                                type="button"
                                className="lm-btn"
                                style={{ minHeight: 38, padding: "6px 12px", fontSize: 14 }}
                                onClick={() => dismissSuggestion(s.key)}
                              >
                                <X size={14} aria-hidden="true" />
                                Dismiss
                              </button>
                            </>
                          )}
                          <Link className="lm-btn lm-btn--ghost" style={{ minHeight: 38, padding: "6px 12px", fontSize: 14 }} to={s.to}>Open</Link>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
              {acceptSuggestion.error && <p role="alert" style={{ fontSize: 15, marginTop: 10 }}>{acceptSuggestion.error}</p>}
            </div>
          </LumineerErrorBoundary>
        </div>
      </div>
    </div>
  );
}
