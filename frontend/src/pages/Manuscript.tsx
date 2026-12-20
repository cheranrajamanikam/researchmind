import { useState } from "react";
import { api } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import { Disclaimer } from "@/components/Analysis";
import { Boundary } from "@/components/states";
import { Button, PageTitle, Pill } from "@/components/ui";
import { useApp, useProjectId } from "@/context/AppContext";

interface MPara { id: number; section_title: string; text: string; origin: string; provider: string; model: string; words: number }
interface LedgerSum { paragraphs: number; by_origin_paragraphs: Record<string, number>; by_origin_words: Record<string, number>; models_used: string[]; policy_note: string }

export default function Manuscript() {
  const pid = useProjectId();
  const { toast } = useApp();
  const res = useApi((s) => api.get<{ paragraphs: MPara[]; ledger: LedgerSum }>(`/projects/${pid}/manuscript`, s), [pid], pid > 0);
  const [sec, setSec] = useState("Introduction");
  const [text, setText] = useState("");
  const [bundle, setBundle] = useState<{ disclaimer: string; word_count: number; overclaim: { findings: unknown[] }; citation_audit: unknown[] } | null>(null);

  const act = useAction(async (fn: () => Promise<void>) => { await fn(); res.reload(); });
  const check = useAction(async () => {
    setBundle(await api.get(`/projects/${pid}/presubmission`));
  });

  return (
    <div className="screen screen--wide">
      <PageTitle
        eyebrow="Authorship & Export"
        title="Manuscript & Disclosure"
        description="Only human-written and explicitly accepted/edited survey paragraphs appear here."
        actions={
          <>
            <Button onClick={() => void act.run(async () => { const r = await api.post<{ imported: number }>(`/projects/${pid}/manuscript/import-survey`); toast(`Imported ${r.imported} accepted paragraph(s)`); })}>Import accepted survey</Button>
            <Button onClick={() => void api.download(`/projects/${pid}/export.md`, "manuscript.md")}>Export MD</Button>
            <Button onClick={() => void api.download(`/projects/${pid}/export.tex`, "manuscript.tex")}>Export LaTeX</Button>
            <Button onClick={() => void api.download(`/projects/${pid}/export.bib`, "references.bib")}>BibTeX</Button>
            <Button onClick={() => void api.download(`/projects/${pid}/export.docx`, "manuscript.docx")}>DOCX</Button>
            <Button variant="primary" onClick={() => void check.run()} disabled={check.busy}>Pre-submission checks</Button>
          </>
        }
      />

      <Boundary res={res}>
        {(d) => (
          <div style={{ display: "grid", gap: 16 }}>
            <section className="panel" style={{ display: "grid", gap: 8 }}>
              <div className="section-head">
                <div><h2>Authorship ledger</h2><p>{d.ledger.policy_note}</p></div>
                <div style={{ display: "flex", gap: 8 }}>
                  <Button onClick={() => void api.download(`/projects/${pid}/disclosure.md`, "ai-disclosure.md")}>Disclosure MD</Button>
                  <Button onClick={() => void api.download(`/projects/${pid}/disclosure.tex`, "ai-disclosure.tex")}>Disclosure LaTeX</Button>
                </div>
              </div>
              <div className="chip-row">
                <Pill tone="teal">Human: {d.ledger.by_origin_paragraphs.human ?? 0} ({d.ledger.by_origin_words.human ?? 0}w)</Pill>
                <Pill tone="blue">AI-edited: {d.ledger.by_origin_paragraphs.ai_drafted_edited ?? 0} ({d.ledger.by_origin_words.ai_drafted_edited ?? 0}w)</Pill>
                <Pill tone="amber">AI-accepted: {d.ledger.by_origin_paragraphs.ai_drafted_accepted ?? 0} ({d.ledger.by_origin_words.ai_drafted_accepted ?? 0}w)</Pill>
              </div>
            </section>

            {bundle && (
              <section className="panel">
                <div className="section-head"><h2>Pre-submission summary</h2><Disclaimer /></div>
                <p className="muted" style={{ fontSize: 12 }}>{bundle.disclaimer}</p>
                <div className="chip-row">
                  <Pill>{bundle.word_count} words</Pill>
                  <Pill tone="amber">{bundle.overclaim.findings.length} strong-wording flags</Pill>
                  <Pill>{bundle.citation_audit.length} citations checked</Pill>
                </div>
              </section>
            )}

            <section className="panel" style={{ display: "grid", gap: 10 }}>
              <h2>Add human-authored paragraph</h2>
              <input value={sec} onChange={(e) => setSec(e.target.value)} placeholder="Section title" aria-label="Section title" />
              <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="Write your paragraph…" aria-label="Paragraph text" />
              <div>
                <Button variant="primary" disabled={!text.trim() || act.busy} onClick={() => void act.run(async () => { await api.post(`/projects/${pid}/manuscript/paragraphs`, { section_title: sec, text }); setText(""); toast("Paragraph added (human origin)"); })}>Add paragraph</Button>
              </div>
            </section>

            {d.paragraphs.map((p) => (
              <article className="panel" key={p.id} style={{ display: "grid", gap: 6 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <b>{p.section_title}</b>
                  <Pill tone={p.origin === "human" ? "teal" : p.origin === "ai_drafted_edited" ? "blue" : "amber"}>
                    {p.origin}{p.model ? ` · ${p.provider}/${p.model}` : ""}
                  </Pill>
                </div>
                <p style={{ margin: 0 }}>{p.text}</p>
              </article>
            ))}
          </div>
        )}
      </Boundary>
    </div>
  );
}
