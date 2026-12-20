import { useState } from "react";
import { api } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import { Button, PageTitle, Pill } from "@/components/ui";
import { useApp, useProjectId } from "@/context/AppContext";

const STAGES = ["Search Plan (CP3)", "Screening & PRISMA (CP4)", "Acquire & Freeze (CP5)", "Paper Cards (CP6)", "Outline (CP7)", "Synthesize (CP8)"] as const;

export default function SurveyPipeline() {
  const pid = useProjectId();
  const { refreshProjects, toast } = useApp();
  const [tab, setTab] = useState(0);
  const [rationale, setRationale] = useState("");
  const [editMap, setEditMap] = useState<Record<number, string>>({});

  const plan = useApi((s) => api.get<{ exists: boolean; plan: { id: number; queries: string[]; sources: string[]; status: string; receipt_id: number | null } | null }>(`/projects/${pid}/survey/plan`, s), [pid], pid > 0);
  const screening = useApi((s) => api.get<{ prisma: Record<string, number>; items: { id: number; title: string; source: string; ai_suggestion: string; ai_reason_quote: string; decision: string }[] }>(`/projects/${pid}/survey/screening`, s), [pid], pid > 0);
  const acqs = useApi((s) => api.get<{ id: number; url: string; status: string; reason: string }[]>(`/projects/${pid}/survey/acquisitions`, s), [pid], pid > 0);
  const cards = useApi((s) => api.get<{ cards: { id: number; paper_title: string; paper_status: string; spot_checked: boolean; agreed: boolean | null; fields: Record<string, { value?: string; page?: number | null; quote?: string }> }[]; agreement_rate: number | null }>(`/projects/${pid}/survey/cards`, s), [pid], pid > 0);
  const outline = useApi((s) => api.get<{ id: number; status: string; sections: { id: string; title: string; notes: string }[] }>(`/projects/${pid}/survey/outline`, s), [pid], pid > 0);
  const paras = useApi((s) => api.get<{ id: number; section_title: string; draft_text: string; effective_text: string; citations: { paper_title: string; page: number; quote: string }[]; unsupported_flags: { sentence: string; reason: string }[]; status: string; provider: string; model: string }[]>(`/projects/${pid}/survey/paragraphs`, s), [pid], pid > 0);

  const run = useAction(async (fn: () => Promise<void>) => { await fn(); await refreshProjects(); });

  const cpBox = (label: string, onConfirm: () => Promise<void>) => (
    <div style={{ borderTop: "1px solid var(--border)", paddingTop: 12, marginTop: 12, display: "grid", gap: 8 }}>
      <label className="field"><span>Rationale for {label}</span><input value={rationale} onChange={(e) => setRationale(e.target.value)} placeholder="Recorded in Decision log…" /></label>
      <div><Button variant="primary" disabled={rationale.trim().length < 5 || run.busy} onClick={() => void run.run(onConfirm)}>{label}</Button></div>
      {run.error && <p className="form-error" role="alert">{run.error}</p>}
    </div>
  );

  return (
    <div className="screen screen--wide">
      <PageTitle eyebrow="Checkpoints 3–8" title="Literature Survey Pipeline" description="Every stage requires your explicit approval before advancing." />
      <div className="tabbar" role="tablist">
        {STAGES.map((label, i) => (
          <button key={label} role="tab" aria-selected={tab === i} className={tab === i ? "active" : ""} onClick={() => setTab(i)}>{label}</button>
        ))}
      </div>

      {tab === 0 && (
        <section className="panel" style={{ display: "grid", gap: 12 }}>
          <div className="section-head">
            <div><h2>Search Plan</h2><p>Draft queries from your topic, edit if needed, approve (CP3), then run discovery.</p></div>
            <Button onClick={() => void run.run(async () => { await api.post(`/projects/${pid}/survey/plan/draft`); plan.reload(); })}>Draft plan</Button>
          </div>
          {plan.data?.plan && (
            <>
              <div className="chip-row">{plan.data.plan.queries.map((q, i) => <Pill key={i} tone="blue">{q}</Pill>)}</div>
              <Pill tone={plan.data.plan.status === "draft" ? "amber" : "teal"}>Status: {plan.data.plan.status}</Pill>
              <div>
                <Button disabled={plan.data.plan.status === "draft" || run.busy} onClick={() => void run.run(async () => { const r = await api.post<{ screening_added: number }>(`/projects/${pid}/survey/plan/${plan.data!.plan!.id}/execute`); toast(`Added ${r.screening_added} candidate(s) to screening`); plan.reload(); screening.reload(); })}>Execute search plan</Button>
              </div>
              {cpBox("Approve Search Plan (CP3)", async () => { await api.post(`/projects/${pid}/survey/plan/${plan.data!.plan!.id}/approve`, { rationale }); setRationale(""); plan.reload(); toast("CP3 approved"); })}
            </>
          )}
        </section>
      )}

      {tab === 1 && (
        <section className="panel" style={{ display: "grid", gap: 12 }}>
          <div className="section-head">
            <div><h2>Screening &amp; PRISMA</h2><p>AI suggestions quote the abstract/source. You confirm or override.</p></div>
            <Button icon="download" onClick={() => void api.download(`/projects/${pid}/survey/prisma.csv`, "prisma.csv")}>Export PRISMA CSV</Button>
          </div>
          {screening.data && (
            <>
              <div className="chip-row">
                <Pill>Identified: {screening.data.prisma.identified}</Pill>
                <Pill tone="teal">Included: {screening.data.prisma.included}</Pill>
                <Pill tone="amber">Excluded: {screening.data.prisma.excluded}</Pill>
                <Pill>Pending: {screening.data.prisma.pending}</Pill>
              </div>
              {screening.data.items.map((it) => (
                <article key={it.id} style={{ border: "1px solid var(--border)", borderRadius: 8, padding: 10 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <b>{it.title}</b>
                    <Pill tone={it.decision === "include" ? "teal" : it.decision === "exclude" ? "amber" : "neutral"}>{it.decision}</Pill>
                  </div>
                  <small className="muted">AI suggestion: <b>{it.ai_suggestion}</b> · “{it.ai_reason_quote}”</small>
                  <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
                    {(["include", "maybe", "exclude"] as const).map((d) => (
                      <Button key={d} variant={it.decision === d ? "primary" : "secondary"} onClick={() => void run.run(async () => { await api.patch(`/survey/screening/${it.id}`, { decision: d }); screening.reload(); })}>{d}</Button>
                    ))}
                  </div>
                </article>
              ))}
              {cpBox("Complete Screening (CP4)", async () => { await api.post(`/projects/${pid}/survey/screening/complete`, { rationale }); setRationale(""); toast("CP4 completed"); })}
            </>
          )}
        </section>
      )}

      {tab === 2 && (
        <section className="panel" style={{ display: "grid", gap: 12 }}>
          <div className="section-head">
            <div><h2>Acquire PDFs &amp; Freeze Corpus</h2><p>HTTPS allowlisted OA URLs only, with SSRF blocking. Un-obtainable papers can be uploaded manually.</p></div>
            <Button onClick={() => void run.run(async () => { await api.post(`/projects/${pid}/survey/acquire`); acqs.reload(); toast("Acquisition pass finished"); })}>Attempt OA fetch</Button>
          </div>
          {(acqs.data ?? []).map((a) => (
            <div key={a.id} style={{ fontSize: 12, borderTop: "1px solid var(--border)", paddingTop: 6 }}>
              <Pill tone={a.status === "downloaded" ? "teal" : "amber"}>{a.status}</Pill> {a.reason} {a.url && <small className="muted">({a.url})</small>}
            </div>
          ))}
          {cpBox("Freeze Corpus (CP5)", async () => { await api.post(`/projects/${pid}/survey/corpus/freeze`, { rationale }); setRationale(""); toast("CP5 frozen"); })}
        </section>
      )}

      {tab === 3 && (
        <section className="panel" style={{ display: "grid", gap: 12 }}>
          <div className="section-head">
            <div><h2>Structured Paper Cards &amp; Spot-Check</h2><p>Six fields with page + quote. Spot-check cards to record human agreement.</p></div>
            <Button onClick={() => void run.run(async () => { await api.post(`/projects/${pid}/survey/cards/build`); cards.reload(); toast("Paper cards built"); })}>Build paper cards</Button>
          </div>
          {cards.data?.agreement_rate !== null && cards.data?.agreement_rate !== undefined && (
            <Pill tone="blue">Spot-check agreement: {Math.round(cards.data.agreement_rate * 100)}%</Pill>
          )}
          {(cards.data?.cards ?? []).map((c) => (
            <article key={c.id} style={{ border: "1px solid var(--border)", borderRadius: 8, padding: 10, display: "grid", gap: 4 }}>
              <b>{c.paper_title}</b>
              {(["problem", "method", "data", "results", "limitations", "future_work"] as const).map((k) => {
                const f = c.fields[k];
                return f?.value ? <small key={k}><b>{k}:</b> {f.value} {f.page ? `(p.${f.page})` : ""}</small> : null;
              })}
              <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
                <Button variant={c.agreed === true ? "primary" : "secondary"} onClick={() => void run.run(async () => { await api.patch(`/survey/cards/${c.id}`, { agreed: true }); cards.reload(); })}>Agree</Button>
                <Button variant={c.agreed === false ? "danger" : "secondary"} onClick={() => void run.run(async () => { await api.patch(`/survey/cards/${c.id}`, { agreed: false }); cards.reload(); })}>Flag mismatch</Button>
              </div>
            </article>
          ))}
          {cpBox("Complete Extraction Review (CP6)", async () => { await api.post(`/projects/${pid}/survey/extraction/complete`, { rationale }); setRationale(""); toast("CP6 recorded"); })}
        </section>
      )}

      {tab === 4 && (
        <section className="panel" style={{ display: "grid", gap: 12 }}>
          <h2>Thematic Survey Outline</h2>
          {(outline.data?.sections ?? []).map((sec, idx) => (
            <div key={sec.id} className="input-action">
              <input value={sec.title} onChange={(e) => {
                const next = [...outline.data!.sections];
                next[idx] = { ...sec, title: e.target.value };
                outline.setData({ ...outline.data!, sections: next });
              }} />
            </div>
          ))}
          {outline.data && (
            <Button onClick={() => void run.run(async () => { await api.put(`/projects/${pid}/survey/outline`, { sections: outline.data!.sections }); toast("Outline saved"); })}>Save outline</Button>
          )}
          {cpBox("Approve Outline (CP7)", async () => { await api.post(`/projects/${pid}/survey/outline/approve`, { rationale }); setRationale(""); outline.reload(); toast("CP7 approved"); })}
        </section>
      )}

      {tab === 5 && (
        <section className="panel" style={{ display: "grid", gap: 12 }}>
          <div className="section-head">
            <div><h2>Synthesize &amp; Accept Paragraphs</h2><p>Every paragraph requires explicit accept/edit/reject before entering the manuscript.</p></div>
            <Button variant="primary" onClick={() => void run.run(async () => { await api.post(`/projects/${pid}/survey/draft`); paras.reload(); toast("Survey paragraphs drafted"); })}>Draft sections</Button>
          </div>
          {(paras.data ?? []).map((p) => (
            <article key={p.id} style={{ border: "1px solid var(--border)", borderRadius: 8, padding: 12, display: "grid", gap: 8 }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <b>{p.section_title}</b>
                <Pill tone={p.status === "accepted" || p.status === "edited" ? "teal" : p.status === "rejected" ? "amber" : "neutral"}>{p.status}</Pill>
              </div>
              <textarea value={editMap[p.id] ?? p.effective_text} onChange={(e) => setEditMap({ ...editMap, [p.id]: e.target.value })} />
              {p.unsupported_flags.length > 0 && (
                <small style={{ color: "var(--amber)" }}>Flagged: {p.unsupported_flags.map((f) => f.reason).join(" · ")}</small>
              )}
              <small className="muted">Provider: {p.provider}{p.model ? `/${p.model}` : ""} · {p.citations.length} resolved citation(s)</small>
              <div style={{ display: "flex", gap: 8 }}>
                <Button variant="primary" onClick={() => void run.run(async () => { await api.patch(`/survey/paragraphs/${p.id}`, { action: "accept" }); paras.reload(); })}>Accept</Button>
                <Button onClick={() => void run.run(async () => { await api.patch(`/survey/paragraphs/${p.id}`, { action: "edit", edited_text: editMap[p.id] ?? p.effective_text }); paras.reload(); })}>Save edit</Button>
                <Button variant="danger" onClick={() => void run.run(async () => { await api.patch(`/survey/paragraphs/${p.id}`, { action: "reject" }); paras.reload(); })}>Reject</Button>
              </div>
            </article>
          ))}
          {cpBox("Accept Survey (CP8)", async () => { await api.post(`/projects/${pid}/survey/accept`, { rationale }); setRationale(""); toast("CP8 completed"); })}
        </section>
      )}
    </div>
  );
}
