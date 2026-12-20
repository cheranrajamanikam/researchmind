import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/api/client";
import { useAction, useApi } from "@/api/hooks";
import { HowComputed } from "@/components/Analysis";
import { Boundary } from "@/components/states";
import { Banner, Button, PageTitle, Pill } from "@/components/ui";
import { useApp, useProjectId } from "@/context/AppContext";
import { viewerLink } from "@/lib/format";

interface GNode { id: string; kind: string; paper_id?: number; label: string; title?: string; year?: number | null; cluster_id?: number | null; cluster_label?: string; color: string; in_corpus_citations: number }
interface GEdge { id: number; layer: string; source: string; target: string; relation: string; paper_id: number | null; page: number | null; quote: string; weight: number }
interface GCluster { id: number; cluster_idx: number; label: string; color: string; paper_ids: number[] }
interface GraphData { nodes: GNode[]; edges: GEdge[]; clusters: GCluster[]; seminal: GNode[]; bridges: GNode[]; degraded: boolean; degraded_message: string; how_computed: string }

export default function LiteratureGraph() {
  const pid = useProjectId();
  const { toast } = useApp();
  const res = useApi((s) => api.get<GraphData>(`/projects/${pid}/graph`, s), [pid], pid > 0);
  const [showCite, setShowCite] = useState(true);
  const [showConcept, setShowConcept] = useState(true);
  const [maxYear, setMaxYear] = useState<number>(2030);
  const [selectedEdge, setSelectedEdge] = useState<GEdge | null>(null);
  const [clusterEdits, setClusterEdits] = useState<Record<number, string>>({});

  const build = useAction(async () => {
    const g = await api.post<GraphData>(`/projects/${pid}/graph/build`);
    res.setData(g);
    toast(`Graph rebuilt (${g.nodes.length} nodes, ${g.edges.length} edges)`);
  });

  const rename = useAction(async (cid: number, label: string) => {
    await api.patch(`/graph/clusters/${cid}`, { label });
    res.reload();
    toast("Cluster renamed");
  });

  const layout = useMemo(() => {
    const d = res.data;
    if (!d) return { nodes: [] as (GNode & { x: number; y: number })[], pos: new Map<string, { x: number; y: number }>(), edges: [] as GEdge[] };
    const visibleNodes = d.nodes.filter((n) => (n.kind === "paper" ? (!n.year || n.year <= maxYear) : showConcept));
    const visSet = new Set(visibleNodes.map((n) => n.id));
    const edges = d.edges.filter((e) => ((e.layer === "citation" && showCite) || (e.layer === "concept" && showConcept)) && visSet.has(e.source) && visSet.has(e.target));
    const cx = 360, cy = 220;
    const papers = visibleNodes.filter((n) => n.kind === "paper");
    const concepts = visibleNodes.filter((n) => n.kind === "concept");
    const pos = new Map<string, { x: number; y: number }>();
    const placed: (GNode & { x: number; y: number })[] = [];
    papers.forEach((n, i) => {
      const a = (2 * Math.PI * i) / Math.max(papers.length, 1);
      const p = { x: cx + Math.cos(a) * 120, y: cy + Math.sin(a) * 95 };
      pos.set(n.id, p); placed.push({ ...n, ...p });
    });
    concepts.forEach((n, i) => {
      const a = (2 * Math.PI * i) / Math.max(concepts.length, 1);
      const p = { x: cx + Math.cos(a) * 230, y: cy + Math.sin(a) * 175 };
      pos.set(n.id, p); placed.push({ ...n, ...p });
    });
    return { nodes: placed, pos, edges };
  }, [res.data, showCite, showConcept, maxYear]);

  return (
    <div className="screen screen--wide">
      <PageTitle
        eyebrow="Interactive Evidence Map"
        title="Literature Graph"
        description="Explore corpus-only citations, semantic clusters, and quote-verified concept/method/dataset links."
        actions={
          <>
            <Button onClick={() => void api.download(`/projects/${pid}/graph/export.graphml`, "graph.graphml")}>GraphML</Button>
            <Button onClick={() => void api.download(`/projects/${pid}/graph/export.csv`, "graph-edges.csv")}>CSV</Button>
            <Button onClick={() => void api.download(`/projects/${pid}/graph/export.bib`, "corpus.bib")}>BibTeX</Button>
            <Button variant="primary" onClick={() => void build.run()} disabled={build.busy}>{build.busy ? "Building…" : "Rebuild graph"}</Button>
          </>
        }
      />
      <Boundary res={res}>
        {(d) => (
          <div style={{ display: "grid", gap: 16 }}>
            {d.degraded && <Banner tone="review" title="Graph truncated for performance">{d.degraded_message}</Banner>}
            <section className="panel" style={{ display: "flex", gap: 16, flexWrap: "wrap", alignItems: "center" }}>
              <label style={{ display: "inline-flex", gap: 6, alignItems: "center" }}><input type="checkbox" checked={showCite} onChange={(e) => setShowCite(e.target.checked)} />Citation layer</label>
              <label style={{ display: "inline-flex", gap: 6, alignItems: "center" }}><input type="checkbox" checked={showConcept} onChange={(e) => setShowConcept(e.target.checked)} />Concept/method/dataset layer</label>
              <label style={{ display: "inline-flex", gap: 8, alignItems: "center" }}>
                <span>Max year: <b>{maxYear}</b></span>
                <input type="range" min={1990} max={2030} value={maxYear} onChange={(e) => setMaxYear(Number(e.target.value))} aria-label="Filter papers up to year" />
              </label>
            </section>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 300px", gap: 16 }}>
              <section className="panel">
                <svg viewBox="0 0 720 440" role="img" aria-label="Literature graph" style={{ width: "100%", height: "auto", display: "block" }}>
                  {layout.edges.map((e) => {
                    const a = layout.pos.get(e.source); const b = layout.pos.get(e.target);
                    if (!a || !b) return null;
                    return (
                      <line
                        key={e.id} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                        stroke={selectedEdge?.id === e.id ? "#e11d48" : e.layer === "citation" ? "#3b6ea5" : "#9ca3af"}
                        strokeWidth={selectedEdge?.id === e.id ? 3 : 1.5}
                        style={{ cursor: "pointer" }}
                        onClick={() => setSelectedEdge(e)}
                      />
                    );
                  })}
                  {layout.nodes.map((n) => {
                    const r = n.kind === "paper" ? 12 + Math.min(10, n.in_corpus_citations * 3) : 7;
                    return (
                      <g key={n.id} transform={`translate(${n.x},${n.y})`}>
                        <circle r={r} fill={n.color} opacity={n.kind === "paper" ? 0.92 : 0.72} />
                        <text x={0} y={r + 12} fontSize={10} textAnchor="middle" fill="currentColor">{n.label.slice(0, 22)}</text>
                      </g>
                    );
                  })}
                </svg>
              </section>

              <aside className="panel" style={{ display: "grid", gap: 12, alignContent: "start" }}>
                <h3 style={{ margin: 0 }}>Edge evidence</h3>
                {!selectedEdge ? (
                  <p className="muted" style={{ fontSize: 12 }}>Click any edge in the graph to inspect its verbatim supporting quote.</p>
                ) : (
                  <div style={{ display: "grid", gap: 6, fontSize: 12 }}>
                    <Pill tone="blue">{selectedEdge.layer} · {selectedEdge.relation}</Pill>
                    <blockquote>“{selectedEdge.quote}”</blockquote>
                    {selectedEdge.paper_id && selectedEdge.page && (
                      <Link to={viewerLink(selectedEdge.paper_id, selectedEdge.page, selectedEdge.quote)}>Open PDF p. {selectedEdge.page}</Link>
                    )}
                  </div>
                )}
                <hr style={{ border: 0, borderTop: "1px solid var(--border)" }} />
                <h3 style={{ margin: 0 }}>Semantic clusters</h3>
                {d.clusters.map((c) => (
                  <div key={c.id} className="input-action">
                    <input value={clusterEdits[c.id] ?? c.label} onChange={(e) => setClusterEdits({ ...clusterEdits, [c.id]: e.target.value })} aria-label={`Cluster ${c.cluster_idx} label`} />
                    <Button onClick={() => void rename.run(c.id, clusterEdits[c.id] ?? c.label)}>Save</Button>
                  </div>
                ))}
                <h3 style={{ margin: 0 }}>Seminal (in-corpus)</h3>
                <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12 }}>{d.seminal.map((s) => <li key={s.id}>{s.label} ({s.in_corpus_citations})</li>)}</ul>
                <h3 style={{ margin: 0 }}>Bridge papers</h3>
                <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12 }}>{d.bridges.length === 0 ? <li>None yet</li> : d.bridges.map((b) => <li key={b.id}>{b.label}</li>)}</ul>
              </aside>
            </div>
            <HowComputed rows={[{ label: "Method", value: d.how_computed }]} />
          </div>
        )}
      </Boundary>
    </div>
  );
}
