import { useEffect, useRef, useState } from "react";
import { EXPORT_PREFIX, NAME } from "@/brand";
import { api, setToken } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import type { EmbeddingStatus, LLMCallRow, OllamaStatus, ProviderInfo } from "@/api/types";
import { Icon } from "@/components/Icon";
import { Button, Modal, PageTitle, Pill, Switch } from "@/components/ui";
import { useApp } from "@/context/AppContext";

const SECTIONS = [
  ["models", "AI & models"],
  ["privacy", "Privacy"],
  ["ledger", "Privacy ledger"],
  ["analysis", "Analysis"],
  ["appearance", "Appearance"],
  ["data", "Data & export"],
] as const;

export default function Settings() {
  const {
    settings, saveSettings, ollama, refreshOllama, projectId,
    dark, toggleTheme, uiMode, setUiMode, reduceMotion, setReduceMotion, reduceTransparency, setReduceTransparency, toast,
  } = useApp();
  const [url, setUrl] = useState(settings?.ollama_url ?? "");
  const [answer, setAnswer] = useState(settings?.answer_model ?? "");
  const [embed, setEmbed] = useState(settings?.embed_model ?? "");
  const [provider, setProvider] = useState<"ollama" | "gemini">(settings?.llm_provider ?? "ollama");
  const [geminiModel, setGeminiModel] = useState(settings?.gemini_model ?? "");
  const [geminiEmbed, setGeminiEmbed] = useState(settings?.gemini_embed_model ?? "");
  const [contactEmail, setContactEmail] = useState(settings?.contact_email ?? "");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [geminiTestMsg, setGeminiTestMsg] = useState("");
  const [tolerance, setTolerance] = useState(settings?.tolerance ?? 5);
  const [tested, setTested] = useState<OllamaStatus | null>(null);
  const [active, setActive] = useState<string>("models");
  const [deleting, setDeleting] = useState(false);
  const [typed, setTyped] = useState("");
  const timer = useRef<number | undefined>(undefined);

  const provInfo = useApi((s) => api.get<ProviderInfo>("/providers", s), [], true);
  const ledger = useApi((s) => api.get<{ total: number; items: LLMCallRow[] }>(`/privacy/ledger?limit=50${projectId ? `&project_id=${projectId}` : ""}`, s), [projectId], true);
  const embStatus = useApi((s) => api.get<EmbeddingStatus>(`/projects/${projectId}/embeddings/status`, s), [projectId], !!projectId);

  useEffect(() => {
    if (!settings) return;
    setUrl(settings.ollama_url);
    setAnswer(settings.answer_model);
    setEmbed(settings.embed_model);
    setProvider(settings.llm_provider ?? "ollama");
    setGeminiModel(settings.gemini_model ?? "");
    setGeminiEmbed(settings.gemini_embed_model ?? "");
    setContactEmail(settings.contact_email ?? "");
    setTolerance(settings.tolerance);
  }, [settings]);
  useEffect(() => { void refreshOllama(); }, [refreshOllama]);

  const test = useAction(async () => setTested(await api.post<OllamaStatus>("/system/ollama/test", { url: url.trim() })));
  const saveModels = useAction(async () => {
    await saveSettings({
      llm_provider: provider,
      ollama_url: url.trim(),
      answer_model: answer,
      embed_model: embed,
      gemini_model: geminiModel.trim(),
      gemini_embed_model: geminiEmbed.trim(),
      contact_email: contactEmail.trim(),
    });
    provInfo.reload();
    embStatus.reload();
    toast("Model settings saved");
  });
  const saveKey = useAction(async () => {
    const r = await api.post<{ masked: string; source: string }>("/settings/gemini-key", { api_key: apiKeyInput.trim() });
    setApiKeyInput("");
    setGeminiTestMsg(`Saved key (${r.masked}) in ${r.source}.`);
    provInfo.reload();
    toast("Gemini key saved");
  });
  const removeKey = useAction(async () => {
    await api.del("/settings/gemini-key");
    setGeminiTestMsg("Gemini key removed.");
    provInfo.reload();
    toast("Gemini key removed");
  });
  const testGemini = useAction(async () => {
    const r = await api.post<{ reachable: boolean; error?: string; models?: string[] }>("/settings/gemini/test", { model: geminiModel.trim() || undefined });
    setGeminiTestMsg(r.reachable ? `Connected (${r.models?.length ?? 0} models available).` : (r.error || "Could not reach Gemini."));
  });
  const reembed = useAction(async () => {
    if (!projectId) return;
    await api.post(`/projects/${projectId}/reembed`);
    toast("Re-embedding job queued");
    embStatus.reload();
  });
  const flip = useAction(async (patch: Parameters<typeof saveSettings>[0]) => {
    await saveSettings(patch);
    provInfo.reload();
    toast("Saved");
  });
  const exportAll = useAction(async () => { await api.download("/data/export", `${EXPORT_PREFIX}-export.zip`, "POST"); toast("Export created"); });
  const wipe = useAction(async () => {
    await api.del("/data", { confirm: "DELETE" });
    setToken(null);
    window.location.assign("/");
  });

  const onTolerance = (v: number) => {
    setTolerance(v);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => void saveSettings({ tolerance: v }).catch(() => toast("Could not save tolerance", "error")), 450);
  };

  if (!settings) return null;
  const status = tested ?? ollama;
  const models = status?.models ?? [];
  const options = (cur: string) => (cur && !models.includes(cur) ? [cur, ...models] : models);
  const dirty =
    provider !== settings.llm_provider ||
    url.trim() !== settings.ollama_url ||
    answer !== settings.answer_model ||
    embed !== settings.embed_model ||
    geminiModel.trim() !== (settings.gemini_model ?? "") ||
    geminiEmbed.trim() !== (settings.gemini_embed_model ?? "") ||
    contactEmail.trim() !== (settings.contact_email ?? "");
  const go = (id: string) => { setActive(id); document.getElementById(`s-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" }); };
  const gem = provInfo.data?.providers.gemini;

  return (
    <div className="screen">
      <PageTitle title="Settings" description="Manage local & cloud models, privacy opt-ins, ledger, and your data." />
      <div className="settings-layout">
        <aside>{SECTIONS.map(([id, label]) => <button key={id} className={active === id ? "active" : ""} onClick={() => go(id)}>{label}</button>)}</aside>
        <main>
          <section className="settings-section" id="s-models">
            <div className="settings-heading">
              <div><h2>AI provider &amp; models</h2><p>Ollama runs locally by default. Gemini is an optional cloud provider.</p></div>
              {status && <Pill tone={status.reachable ? "teal" : "amber"}><i className="status-dot" /> {status.reachable ? "Ollama connected" : "Ollama offline"}</Pill>}
            </div>
            <label>Default LLM provider
              <select value={provider} onChange={(e) => setProvider(e.target.value as "ollama" | "gemini")}>
                <option value="ollama">Local Ollama (default, private)</option>
                <option value="gemini">Google Gemini (requires Cloud opt-in)</option>
              </select>
            </label>
            <label>Ollama URL
              <div className="input-action">
                <input value={url} onChange={(e) => { setUrl(e.target.value); setTested(null); }} inputMode="url" spellCheck={false} />
                <Button onClick={() => void test.run()} disabled={test.busy || !url.trim()}>{test.busy ? "Testing…" : "Test connection"}</Button>
              </div>
              <small>{status ? (status.reachable ? `Connected · Ollama ${status.version} · ${status.models.length} models installed` : status.error || "Could not reach Ollama at this address.") : "Checking…"}</small>
            </label>
            <div className="two-col">
              <label>Ollama answer model
                <select value={answer} onChange={(e) => setAnswer(e.target.value)}>{options(answer).map((m) => <option key={m} value={m}>{m}{models.includes(m) ? "" : " (not installed)"}</option>)}</select>
              </label>
              <label>Ollama embedding model
                <select value={embed} onChange={(e) => setEmbed(e.target.value)}>{options(embed).map((m) => <option key={m} value={m}>{m}{models.includes(m) ? "" : " (not installed)"}</option>)}</select>
              </label>
            </div>
            <hr style={{ border: 0, borderTop: "1px solid var(--border)", margin: "12px 0" }} />
            <div className="two-col">
              <label>Gemini answer model
                <input value={geminiModel} onChange={(e) => setGeminiModel(e.target.value)} placeholder="e.g. gemini-4-hydrogen" spellCheck={false} />
              </label>
              <label>Gemini embedding model
                <input value={geminiEmbed} onChange={(e) => setGeminiEmbed(e.target.value)} placeholder="e.g. gemini-embedding-001" spellCheck={false} />
              </label>
            </div>
            <label>Gemini API key {gem?.configured ? <Pill tone="teal">Stored: {gem.key_masked} ({gem.key_source})</Pill> : <Pill>Not configured</Pill>}
              <div className="input-action">
                <input type="password" value={apiKeyInput} onChange={(e) => setApiKeyInput(e.target.value)} placeholder="Paste new key (never returned by API)" autoComplete="off" />
                <Button onClick={() => void saveKey.run()} disabled={saveKey.busy || apiKeyInput.trim().length < 8}>Save key</Button>
                <Button onClick={() => void testGemini.run()} disabled={testGemini.busy || !gem?.configured}>Test</Button>
                {gem?.configured && <Button variant="danger" onClick={() => void removeKey.run()} disabled={removeKey.busy}>Remove</Button>}
              </div>
              {geminiTestMsg && <small>{geminiTestMsg}</small>}
              {saveKey.error && <small className="form-error">{saveKey.error}</small>}
            </label>
            <label>Contact email (polite-pool APIs like OpenAlex / Unpaywall)
              <input value={contactEmail} onChange={(e) => setContactEmail(e.target.value)} placeholder="you@university.edu (optional)" />
            </label>
            {embStatus.data && embStatus.data.stale_chunks > 0 && (
              <div className="online-explainer active">
                <Icon name="archive" />
                <div>
                  <b>{embStatus.data.stale_chunks} stale embeddings detected</b>
                  <p>Active embedder is {embStatus.data.provider}/{embStatus.data.model}. Re-embed so semantic search uses consistent vectors.</p>
                </div>
                <Button onClick={() => void reembed.run()} disabled={reembed.busy}>Re-embed</Button>
              </div>
            )}
            {saveModels.error && <p className="form-error" role="alert">{saveModels.error}</p>}
            <div><Button variant="primary" onClick={() => void saveModels.run()} disabled={!dirty || saveModels.busy}>Save model settings</Button></div>
          </section>

          <section className="settings-section" id="s-privacy">
            <div className="settings-heading">
              <div><h2>Cloud LLM (Gemini)</h2><p>Separate opt-in. Off by default.</p></div>
              <Switch checked={settings.cloud_enabled} onChange={(v) => void flip.run({ cloud_enabled: v })} label="Cloud LLM" disabled={flip.busy} />
            </div>
            <div className={`online-explainer ${settings.cloud_enabled ? "active" : ""}`}>
              <Icon name={settings.cloud_enabled ? "wifi" : "archive"} />
              <div>
                <b>{settings.cloud_enabled ? "Paper excerpts will be sent to Google" : "Cloud LLM is off"}</b>
                <p>When enabled, tasks routed to Gemini send retrieved paper excerpts to Google APIs unless the project is marked local-only.</p>
              </div>
            </div>

            <div className="settings-heading" style={{ marginTop: 16 }}>
              <div><h2>Online discovery</h2><p>Search OpenAlex, Semantic Scholar and arXiv with short queries (≤100 chars).</p></div>
              <Switch checked={settings.online_discovery} onChange={(v) => void flip.run({ online_discovery: v })} label="Online discovery" disabled={flip.busy} />
            </div>
            <div className={`online-explainer ${settings.online_discovery ? "active" : ""}`}>
              <Icon name={settings.online_discovery ? "wifi" : "archive"} />
              <div>
                <b>{settings.online_discovery ? "Online discovery is active" : "Local mode only"}</b>
                <p>Never sends paper content, notes, or embeddings. Every run saves a search receipt.</p>
              </div>
            </div>

            <div className="settings-heading" style={{ marginTop: 16 }}>
              <div><h2>Open-access PDF fetching</h2><p>Separate opt-in to download OA PDFs (Unpaywall / arXiv) with SSRF protection.</p></div>
              <Switch checked={settings.pdf_fetch} onChange={(v) => void flip.run({ pdf_fetch: v })} label="PDF fetching" disabled={flip.busy} />
            </div>
          </section>

          <section className="settings-section" id="s-ledger">
            <div className="settings-heading">
              <div><h2>Privacy ledger (LLM calls)</h2><p>Records provider, model, task, chunk IDs, hashes, latency, and status. Prompts are omitted by default.</p></div>
              <Button icon="download" onClick={() => void api.download(`/privacy/ledger.csv${projectId ? `?project_id=${projectId}` : ""}`, "llm-privacy-ledger.csv")}>Export CSV</Button>
            </div>
            {ledger.data && ledger.data.items.length === 0 && <p className="muted">No LLM calls recorded yet.</p>}
            {ledger.data && ledger.data.items.length > 0 && (
              <div style={{ overflowX: "auto" }}>
                <table className="table">
                  <thead><tr><th>Time</th><th>Provider</th><th>Model</th><th>Task</th><th>Status</th><th>Latency</th></tr></thead>
                  <tbody>
                    {ledger.data.items.slice(0, 25).map((r) => (
                      <tr key={r.id}>
                        <td>{r.created_at ? new Date(r.created_at).toLocaleTimeString() : ""}</td>
                        <td>{r.provider}</td>
                        <td>{r.model || "—"}</td>
                        <td>{r.task}</td>
                        <td><Pill tone={r.status === "ok" ? "teal" : r.status === "blocked" ? "amber" : "neutral"}>{r.status}{r.error_code ? ` (${r.error_code})` : ""}</Pill></td>
                        <td>{r.latency_ms}ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="settings-section" id="s-analysis">
            <div className="settings-heading"><div><h2>Analysis defaults</h2><p>Choose how {NAME} supports your reading process.</p></div></div>
            <div className="setting-row">
              <div><b>Think-first by default</b><p>New projects ask for your prediction before revealing extracted comparisons.</p></div>
              <Switch checked={settings.think_first_default} onChange={(v) => void flip.run({ think_first_default: v })} label="Think-first by default" />
            </div>
            <label>Numeric comparison tolerance
              <div className="range-row"><input type="range" min={0} max={20} value={tolerance} onChange={(e) => onTolerance(Number(e.target.value))} aria-label="Numeric comparison tolerance" /><b>{tolerance}%</b></div>
              <small>Values within this range are treated as approximately equivalent, not identical.</small>
            </label>
          </section>

          <section className="settings-section" id="s-appearance">
            <div className="settings-heading"><div><h2>Appearance</h2><p>Preferences are remembered on this device.</p></div></div>
            <div className="setting-row">
              <div><b>Interface mode</b><p>Switch between the classic workspace and Lumineer editorial mode.</p></div>
              <div className="segmented" role="group" aria-label="Interface mode">
                <button type="button" className={uiMode === "legacy" ? "active" : ""} aria-pressed={uiMode === "legacy"} onClick={() => setUiMode("legacy")}>Legacy</button>
                <button type="button" className={uiMode === "lumineer" ? "active" : ""} aria-pressed={uiMode === "lumineer"} onClick={() => setUiMode("lumineer")}>Lumineer</button>
              </div>
            </div>
            <div className="setting-row"><div><b>Dark theme</b><p>Easier on the eyes in low light.</p></div><Switch checked={dark} onChange={toggleTheme} label="Dark theme" /></div>
            <div className="setting-row"><div><b>Reduce motion</b><p>Disables smooth scroll, 3D tilt, particles, and animated transitions.</p></div><Switch checked={reduceMotion} onChange={setReduceMotion} label="Reduce motion" /></div>
            <div className="setting-row"><div><b>Reduce transparency</b><p>Uses solid card surfaces instead of frosted glass blur.</p></div><Switch checked={reduceTransparency} onChange={setReduceTransparency} label="Reduce transparency" /></div>
          </section>

          <section className="settings-section" id="s-data">
            <div className="settings-heading"><div><h2>Your data</h2><p>Export a portable archive or permanently remove local data.</p></div></div>
            <div className="setting-row"><div><b>Export all data</b><p>Papers, extracted fields, projects, threads, decisions and provenance logs as a zip.</p></div>
              <Button icon="download" onClick={() => void exportAll.run()} disabled={exportAll.busy}>{exportAll.busy ? "Creating…" : "Create export"}</Button></div>
            {exportAll.error && <p className="form-error" role="alert">{exportAll.error}</p>}
            <div className="setting-row"><div><b>Delete all data</b><p>This permanently removes {NAME} data from this device, including your account and every PDF.</p></div>
              <Button variant="danger" onClick={() => { setTyped(""); setDeleting(true); }}>Delete data…</Button></div>
          </section>
        </main>
      </div>

      {deleting && (
        <Modal title={`Delete all ${NAME} data?`} onClose={() => setDeleting(false)}
          actions={<><Button onClick={() => setDeleting(false)}>Cancel</Button><Button variant="danger" disabled={typed !== "DELETE" || wipe.busy} onClick={() => void wipe.run()}>{wipe.busy ? "Deleting…" : "Delete everything"}</Button></>}>
          <p>Every project, paper, thread, decision and note will be erased, along with the stored PDFs and your account. <b>This cannot be undone.</b></p>
          <label>Type <b>DELETE</b> to confirm<input value={typed} onChange={(e) => setTyped(e.target.value)} autoFocus autoComplete="off" /></label>
          {wipe.error && <p className="form-error" role="alert">{wipe.error}</p>}
        </Modal>
      )}
    </div>
  );
}
