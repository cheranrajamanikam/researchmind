import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import { Boundary } from "@/components/states";
import { Button, PageTitle, Pill } from "@/components/ui";
import { useApp, useProjectId } from "@/context/AppContext";

interface TaxonomyDomain {
  id: string;
  label: string;
  subfields: { id: string; label: string; custom?: boolean }[];
  problem_types: string[];
  modalities: string[];
  custom?: boolean;
}
interface Taxonomy {
  version: string;
  domains: TaxonomyDomain[];
  constraints: {
    target_venues: string[];
    compute_budgets: string[];
    languages: string[];
    ethics_options: string[];
  };
}
interface BriefData {
  id: number;
  version: number;
  status: string;
  interdisciplinary: boolean;
  domains: string[];
  selections: Record<string, { subfields: string[]; problem_types: string[]; modalities: string[]; other?: string }>;
  constraints: Record<string, string>;
  skipped: string[];
  summary_notes: string;
}

const STEPS = ["Domains", "Sublevels", "Constraints", "Review & Confirm"] as const;

export default function ResearchBrief() {
  const pid = useProjectId();
  const nav = useNavigate();
  const { ollama, refreshProjects, toast } = useApp();
  const taxRes = useApi((s) => api.get<Taxonomy>("/taxonomy", s), [], true);
  const briefRes = useApi((s) => api.get<{ exists: boolean; brief: BriefData | null }>(`/projects/${pid}/brief`, s), [pid], pid > 0);
  const versionsRes = useApi((s) => api.get<BriefData[]>(`/projects/${pid}/brief/versions`, s), [pid], pid > 0);

  const [step, setStep] = useState(0);
  const [domains, setDomains] = useState<string[]>([]);
  const [selections, setSelections] = useState<BriefData["selections"]>({});
  const [constraints, setConstraints] = useState<Record<string, string>>({});
  const [skipped, setSkipped] = useState<string[]>([]);
  const [notes, setNotes] = useState("");
  const [version, setVersion] = useState<number | null>(null);
  const [conflictMsg, setConflictMsg] = useState("");
  const [rationale, setRationale] = useState("");
  const [customDomain, setCustomDomain] = useState("");
  const [aiOpts, setAiOpts] = useState<string[]>([]);
  const [aiNote, setAiNote] = useState("");
  const [hydrated, setHydrated] = useState(false);
  const autosaveRef = useRef<number | undefined>(undefined);

  useEffect(() => {
    setHydrated(false);
  }, [pid]);

  useEffect(() => {
    if (hydrated || !briefRes.data) return;
    const b = briefRes.data.brief;
    if (b) {
      setDomains(b.domains ?? []);
      setSelections(b.selections ?? {});
      setConstraints(b.constraints ?? {});
      setSkipped(b.skipped ?? []);
      setNotes(b.summary_notes ?? "");
      setVersion(b.version);
    } else {
      setDomains([]); setSelections({}); setConstraints({}); setSkipped([]); setNotes(""); setVersion(null);
    }
    setHydrated(true);
  }, [briefRes.data, hydrated]);

  const persistDraft = async (override?: Partial<{ domains: string[]; selections: BriefData["selections"]; constraints: Record<string, string>; skipped: string[]; summary_notes: string }>) => {
    if (!pid) return;
    try {
      const res = await api.post<{ brief: BriefData }>(`/projects/${pid}/brief`, {
        domains: override?.domains ?? domains,
        selections: override?.selections ?? selections,
        constraints: override?.constraints ?? constraints,
        skipped: override?.skipped ?? skipped,
        summary_notes: override?.summary_notes ?? notes,
        base_version: version,
      });
      setVersion(res.brief.version);
      setConflictMsg("");
    } catch (e) {
      if (e instanceof ApiError && e.code === "BRIEF_VERSION_CONFLICT") {
        setConflictMsg(e.message);
      }
    }
  };

  useEffect(() => {
    if (!hydrated || !pid || domains.length === 0) return;
    window.clearTimeout(autosaveRef.current);
    autosaveRef.current = window.setTimeout(() => void persistDraft(), 700);
    return () => window.clearTimeout(autosaveRef.current);
  }, [domains, selections, constraints, skipped, notes]); // eslint-disable-line react-hooks/exhaustive-deps

  const toggleDomain = (id: string) => {
    setDomains((cur) => {
      const next = cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id];
      if (!cur.includes(id) && !selections[id]) {
        setSelections((s) => ({ ...s, [id]: { subfields: [], problem_types: [], modalities: [], other: "" } }));
      }
      return next;
    });
  };

  const toggleItem = (domId: string, field: "subfields" | "problem_types" | "modalities", val: string) => {
    setSelections((s) => {
      const cur = s[domId] ?? { subfields: [], problem_types: [], modalities: [], other: "" };
      const arr = cur[field] ?? [];
      const next = arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val];
      return { ...s, [domId]: { ...cur, [field]: next } };
    });
    setSkipped((sk) => sk.filter((k) => k !== `${domId}.${field}`));
  };

  const toggleSkip = (key: string) => {
    setSkipped((sk) => (sk.includes(key) ? sk.filter((x) => x !== key) : [...sk, key]));
  };

  const addDomainNode = useAction(async () => {
    const res = await api.post<{ node_id: string }>("/taxonomy/nodes", { level: "domain", label: customDomain.trim() });
    setCustomDomain("");
    taxRes.reload();
    toggleDomain(res.node_id);
    toast("Added custom domain");
  });

  const suggest = useAction(async (level: string) => {
    const res = await api.post<{ available: boolean; options: string[]; note?: string; reason?: string }>(
      `/projects/${pid}/brief/suggest`,
      { level, context: { domains, selections } },
    );
    if (res.available) {
      setAiOpts(res.options);
      setAiNote(res.note ?? "AI suggestion");
    } else {
      setAiOpts([]);
      setAiNote(res.reason ?? "Model unavailable.");
    }
  });

  const confirm = useAction(async () => {
    const saved = await api.post<{ brief: BriefData }>(`/projects/${pid}/brief`, {
      domains, selections, constraints, skipped, summary_notes: notes, base_version: version,
    });
    setVersion(saved.brief.version);
    await api.post(`/projects/${pid}/brief/confirm`, { rationale: rationale.trim(), version: saved.brief.version });
    await refreshProjects();
    briefRes.reload();
    versionsRes.reload();
    toast(`Brief v${saved.brief.version} confirmed (Checkpoint 1)`);
    nav("/topics");
  });

  const selectedDomainObjs = useMemo(() => {
    const map = new Map((taxRes.data?.domains ?? []).map((d) => [d.id, d]));
    return domains.map((id) => map.get(id)).filter((x): x is TaxonomyDomain => Boolean(x));
  }, [taxRes.data, domains]);

  const modelReachable = ollama?.reachable ?? false;
  const sublevelsReady = selectedDomainObjs.every((d) => {
    const sel = selections[d.id];
    const hasSub = (sel?.subfields?.length ?? 0) > 0 || skipped.includes(`${d.id}.subfields`) || Boolean(sel?.other?.trim());
    const hasProb = (sel?.problem_types?.length ?? 0) > 0 || skipped.includes(`${d.id}.problem_types`) || Boolean(sel?.other?.trim());
    const hasMod = (sel?.modalities?.length ?? 0) > 0 || skipped.includes(`${d.id}.modalities`) || Boolean(sel?.other?.trim());
    return hasSub && hasProb && hasMod;
  });

  return (
    <div className="screen">
      <PageTitle
        eyebrow="Checkpoint 1 · Research Brief"
        title="Research Brief Wizard"
        description="Click domains and cascading sublevels to define your paper scope. Every skipped field is recorded explicitly."
        actions={version ? <Pill tone="blue">Draft v{version}{domains.length > 1 ? " · Interdisciplinary" : ""}</Pill> : undefined}
      />

      {conflictMsg && (
        <div className="banner banner--warning" role="alert">
          <span><b>Version conflict:</b> {conflictMsg}</span>
          <Button onClick={() => { setHydrated(false); briefRes.reload(); setConflictMsg(""); }}>Reload latest</Button>
        </div>
      )}

      <div className="tabbar" role="tablist" aria-label="Brief wizard steps">
        {STEPS.map((label, i) => (
          <button
            key={label}
            type="button"
            role="tab"
            aria-selected={step === i}
            className={step === i ? "active" : ""}
            onClick={() => setStep(i)}
            disabled={i > 0 && domains.length === 0}
          >
            {i + 1}. {label}
          </button>
        ))}
      </div>

      <Boundary res={taxRes}>
        {(tax) => (
          <section className="panel" style={{ display: "grid", gap: 16 }}>
            {step === 0 && (
              <>
                <div className="section-head">
                  <div>
                    <h2>Pick one or more research domains</h2>
                    <p>Click-only selection. Choosing 2+ enables the interdisciplinary flag.</p>
                  </div>
                  {domains.length > 1 && <Pill tone="teal">Interdisciplinary ({domains.length})</Pill>}
                </div>
                <div className="chip-row" role="group" aria-label="Research domains">
                  {tax.domains.map((d) => {
                    const active = domains.includes(d.id);
                    return (
                      <button
                        key={d.id}
                        type="button"
                        aria-pressed={active}
                        className={`button ${active ? "button--primary" : "button--secondary"}`}
                        onClick={() => toggleDomain(d.id)}
                      >
                        {d.label}
                      </button>
                    );
                  })}
                </div>
                <div className="input-action" style={{ maxWidth: 420 }}>
                  <input value={customDomain} onChange={(e) => setCustomDomain(e.target.value)} placeholder="Other domain (free text)" aria-label="Custom domain" />
                  <Button onClick={() => void addDomainNode.run()} disabled={!customDomain.trim() || addDomainNode.busy}>Add</Button>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <small className="muted">Taxonomy v{tax.version} · {tax.domains.length} domains available</small>
                  <Button variant="primary" disabled={domains.length === 0} onClick={() => setStep(1)}>Continue</Button>
                </div>
              </>
            )}

            {step === 1 && (
              <>
                <div className="section-head">
                  <div><h2>Sublevels for selected domains</h2><p>Select options or explicitly skip each level so gaps stay visible.</p></div>
                  <Button
                    disabled={!modelReachable || suggest.busy}
                    title={modelReachable ? "Ask AI to suggest options" : "Model unavailable — start Ollama or configure a provider"}
                    onClick={() => void suggest.run("subfield")}
                  >
                    Suggest options (AI)
                  </Button>
                </div>
                {!modelReachable && <small className="muted">AI suggestions disabled: local model is not reachable.</small>}
                {aiOpts.length > 0 && (
                  <div className="online-explainer" role="region" aria-label="AI suggested options">
                    <div>
                      <Pill tone="blue">AI suggestion</Pill>
                      <small style={{ marginLeft: 8 }}>{aiNote}</small>
                      <div className="chip-row" style={{ marginTop: 6 }}>
                        {aiOpts.map((opt) => (
                          <button
                            key={opt}
                            type="button"
                            className="button button--secondary"
                            onClick={() => {
                              const first = selectedDomainObjs[0];
                              if (first) toggleItem(first.id, "subfields", opt);
                            }}
                          >
                            + {opt}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {selectedDomainObjs.map((d) => {
                  const sel = selections[d.id] ?? { subfields: [], problem_types: [], modalities: [], other: "" };
                  return (
                    <article key={d.id} style={{ border: "1px solid var(--border)", borderRadius: 10, padding: 14, display: "grid", gap: 12 }}>
                      <h3 style={{ margin: 0 }}>{d.label}</h3>
                      {(["subfields", "problem_types", "modalities"] as const).map((field) => {
                        const skipKey = `${d.id}.${field}`;
                        const isSkipped = skipped.includes(skipKey);
                        const opts = field === "subfields" ? d.subfields.map((s) => s.label) : d[field];
                        const heading = field === "subfields" ? "Subfields" : field === "problem_types" ? "Problem type" : "Data / modality";
                        return (
                          <div key={field}>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                              <b style={{ fontSize: 12 }}>{heading}</b>
                              <button type="button" className="link-button" onClick={() => toggleSkip(skipKey)}>
                                {isSkipped ? "Unskip" : "Skip this level"}
                              </button>
                            </div>
                            {isSkipped ? (
                              <Pill tone="amber">Skipped explicitly</Pill>
                            ) : (
                              <div className="chip-row">
                                {opts.map((opt) => {
                                  const on = sel[field]?.includes(opt) ?? false;
                                  return (
                                    <button
                                      key={opt}
                                      type="button"
                                      aria-pressed={on}
                                      className={`button ${on ? "button--primary" : "button--secondary"}`}
                                      onClick={() => toggleItem(d.id, field, opt)}
                                    >
                                      {opt}
                                    </button>
                                  );
                                })}
                              </div>
                            )}
                          </div>
                        );
                      })}
                      <label className="field">
                        <span>Other (free text for {d.label})</span>
                        <input
                          value={sel.other ?? ""}
                          onChange={(e) => setSelections((s) => ({ ...s, [d.id]: { ...sel, other: e.target.value } }))}
                          placeholder="Add custom subfield, problem type, or modality…"
                        />
                      </label>
                    </article>
                  );
                })}
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <Button onClick={() => setStep(0)}>Back</Button>
                  <Button variant="primary" disabled={!sublevelsReady} onClick={() => setStep(2)}>Continue</Button>
                </div>
              </>
            )}

            {step === 2 && (
              <>
                <h2>Constraints &amp; notes</h2>
                <div className="two-col">
                  <label className="field"><span>Target venue</span>
                    <select value={constraints.target_venue ?? ""} onChange={(e) => setConstraints({ ...constraints, target_venue: e.target.value })}>
                      <option value="">Select or leave blank…</option>
                      {tax.constraints.target_venues.map((v) => <option key={v} value={v}>{v}</option>)}
                    </select>
                  </label>
                  <label className="field"><span>Deadline</span>
                    <input type="date" value={constraints.deadline ?? ""} onChange={(e) => setConstraints({ ...constraints, deadline: e.target.value })} />
                  </label>
                  <label className="field"><span>Compute budget</span>
                    <select value={constraints.compute_budget ?? ""} onChange={(e) => setConstraints({ ...constraints, compute_budget: e.target.value })}>
                      <option value="">Select…</option>
                      {tax.constraints.compute_budgets.map((v) => <option key={v} value={v}>{v}</option>)}
                    </select>
                  </label>
                  <label className="field"><span>Language</span>
                    <select value={constraints.languages ?? ""} onChange={(e) => setConstraints({ ...constraints, languages: e.target.value })}>
                      <option value="">Select…</option>
                      {tax.constraints.languages.map((v) => <option key={v} value={v}>{v}</option>)}
                    </select>
                  </label>
                </div>
                <label className="field"><span>Ethics / IRB</span>
                  <select value={constraints.ethics ?? ""} onChange={(e) => setConstraints({ ...constraints, ethics: e.target.value })}>
                    <option value="">Select…</option>
                    {tax.constraints.ethics_options.map((v) => <option key={v} value={v}>{v}</option>)}
                  </select>
                </label>
                <label className="field"><span>Scope notes / initial question</span>
                  <textarea value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Any extra context for topic generation and search planning…" />
                </label>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <Button onClick={() => setStep(1)}>Back</Button>
                  <Button variant="primary" onClick={() => setStep(3)}>Review brief</Button>
                </div>
              </>
            )}

            {step === 3 && (
              <>
                <h2>Review &amp; confirm Research Brief (Checkpoint 1)</h2>
                <p><b>Domains:</b> {selectedDomainObjs.map((d) => d.label).join(", ")} {domains.length > 1 && <Pill tone="teal">Interdisciplinary</Pill>}</p>
                {skipped.length > 0 && (
                  <p><b>Explicitly skipped levels:</b> {skipped.join(", ")}</p>
                )}
                {notes && <p><b>Notes:</b> {notes}</p>}
                <label className="field">
                  <span>Rationale for confirming this brief (recorded in Decision log)</span>
                  <textarea value={rationale} onChange={(e) => setRationale(e.target.value)} placeholder="Why is this scope ready for topic exploration?" />
                </label>
                {confirm.error && <p className="form-error" role="alert">{confirm.error}</p>}
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <Button onClick={() => setStep(2)}>Back</Button>
                  <Button variant="primary" disabled={confirm.busy || rationale.trim().length < 5} onClick={() => void confirm.run()}>
                    Confirm brief &amp; advance to Topics
                  </Button>
                </div>
              </>
            )}
          </section>
        )}
      </Boundary>
    </div>
  );
}
