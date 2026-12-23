import { lazy, Suspense, useEffect, useState } from "react";
import { motion, useScroll, useTransform } from "motion/react";
import {
  BookOpen,
  Compass,
  FileCheck2,
  FlaskConical,
  GraduationCap,
  Lock,
  LockOpen,
  Moon,
  Scale,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { NAME, TAGLINE } from "@/brand";
import { useApp } from "@/context/AppContext";
import { JourneyIllustration, LibraryShelfArt } from "../components/Illustrations";
import { LumineerErrorBoundary } from "../components/LumineerErrorBoundary";
import { LumineerLogo } from "../components/LumineerLogo";
import { useWebGLSupport } from "../hooks/useWebGLSupport";
import type { Graph3DEdge } from "../three/Graph3D";

const HeroLumenScene = lazy(() => import("../three/HeroLumenScene"));
const Graph3D = lazy(() => import("../three/Graph3D"));

const AUDIENCE = [
  { label: "Doctoral researchers", icon: GraduationCap, benefit: "Organize years of reading into verifiable themes with every quote tied to its page." },
  { label: "Research scientists", icon: FlaskConical, benefit: "Compare reported setups, surface contradictions, and check numeric consistency." },
  { label: "Postgraduate students", icon: BookOpen, benefit: "Build structured literature briefs without inventing or losing citations." },
  { label: "Academic authors", icon: FileCheck2, benefit: "Accept or edit every drafted paragraph and export an AI-use disclosure." },
  { label: "Reviewers", icon: Scale, benefit: "Inspect strong wording, missing setup details, and cited passages side by side." },
];

const JOURNEY_STEPS = [
  { title: "Choose your domains", desc: "Pick one or more disciplines with cascading subfields and explicit constraints." },
  { title: "Confirm your brief", desc: "Checkpoint 1 locks a versioned Research Brief into your Decision Log." },
  { title: "Compare evidence-backed topics", desc: "Weight candidates using your own criteria — never an opaque AI score." },
  { title: "Approve the search", desc: "Review every short query before discovery searches local or opt-in indexes." },
  { title: "Screen the papers", desc: "Confirm include or exclude decisions against verbatim abstract quotes and PRISMA counts." },
  { title: "Extract with quotes", desc: "Inspect two-pass extracted setup fields and spot-check structured paper cards." },
  { title: "Read a verified survey", desc: "Approve an editable outline, then accept, edit, or reject every drafted paragraph." },
  { title: "Explore the literature graph", desc: "Follow corpus-only citations and quote-verified concept links across themes." },
  { title: "Write, accept, export", desc: "Export Markdown, LaTeX, BibTeX, or DOCX together with an AI-use disclosure." },
];

const CHECKPOINTS = [
  "Confirm Research Brief",
  "Select Topic",
  "Approve Search Plan",
  "Complete Screening",
  "Freeze Corpus",
  "Review Extractions",
  "Approve Survey Outline",
  "Accept Survey Paragraphs",
];

const SAMPLE_NODES = [
  { id: "n1", label: "Retrieval Depth (2024)", kind: "paper", citations: 2 },
  { id: "n2", label: "Replication Study (2025)", kind: "paper", citations: 1 },
  { id: "n3", label: "Position Sensitivity (2024)", kind: "paper", citations: 1 },
  { id: "n4", label: "Faithfulness Metrics (2023)", kind: "paper", citations: 2 },
  { id: "c1", label: "Natural Questions", kind: "concept", citations: 0 },
  { id: "c2", label: "Citation Precision", kind: "concept", citations: 0 },
];

const SAMPLE_EDGES: Graph3DEdge[] = [
  { id: "e1", source: "n2", target: "n1", relation: "replicates", quote: "Under our replicated setup, Adaptive Retrieval obtains 41.2 exact match on Natural Questions.", page: 1 },
  { id: "e2", source: "n1", target: "c1", relation: "dataset", quote: "We evaluate on Natural Questions using the standard train, dev and test split.", page: 2 },
  { id: "e3", source: "n2", target: "c1", relation: "dataset", quote: "We evaluate on Natural Questions with normalized answer aliases.", page: 2 },
  { id: "e4", source: "n3", target: "c2", relation: "studies", quote: "Performance degrades when the relevant passage is in the middle of long context.", page: 1 },
  { id: "e5", source: "n4", target: "c2", relation: "metric", quote: "Citation precision declines when distractors enter the retrieved context.", page: 2 },
];

export default function LandingPage({
  onBegin,
  onSignIn,
}: {
  onBegin: () => void;
  onSignIn: () => void;
}) {
  const { dark, toggleTheme, reduceMotion } = useApp();
  const webgl = useWebGLSupport();
  const { scrollYProgress } = useScroll();
  const [compact, setCompact] = useState(false);
  const [citeOpen, setCiteOpen] = useState(false);
  const [openGates, setOpenGates] = useState<number>(3);
  const [privacySwitches, setPrivacySwitches] = useState({ cloud: false, discovery: false, pdf: false });
  const [sampleEdge, setSampleEdge] = useState<Graph3DEdge>(SAMPLE_EDGES[0]);

  const beamShift = useTransform(scrollYProgress, [0.12, 0.35], [-18, 18]);

  useEffect(() => {
    const onScroll = () => setCompact(window.scrollY > 48);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (reduceMotion) return;
    let mounted = true;
    let lenisInst: { raf: (t: number) => void; destroy: () => void } | null = null;
    let rafId = 0;
    void import("lenis").then(({ default: Lenis }) => {
      if (!mounted) return;
      lenisInst = new Lenis({ smoothWheel: true, duration: 1.05 });
      const loop = (time: number) => {
        if (!mounted || document.hidden) return;
        lenisInst?.raf(time);
        rafId = requestAnimationFrame(loop);
      };
      rafId = requestAnimationFrame(loop);
    }).catch(() => undefined);
    return () => {
      mounted = false;
      if (rafId) cancelAnimationFrame(rafId);
      lenisInst?.destroy();
    };
  }, [reduceMotion]);

  const headlineWords = ["Illuminate", "the", "literature."];

  return (
    <div className="lm-paper-grain" style={{ minHeight: "100vh", background: "var(--lm-bg)", color: "var(--lm-ink)", overflowX: "clip" }}>
      <motion.div className="lm-progress-bar" style={{ scaleX: scrollYProgress, width: "100%" }} aria-hidden="true" />

      {/* 1. Floating pill navigation */}
      <header className={`lm-nav lm-glass ${compact ? "lm-nav--compact" : ""}`}>
        <a href="#top" style={{ textDecoration: "none" }} aria-label={`${NAME} home`}>
          <LumineerLogo size={32} />
        </a>
        <nav className="lm-nav-links" aria-label="Landing sections" style={{ display: "flex", gap: 18, flexWrap: "wrap", alignItems: "center" }}>
          <a href="#evidence" style={{ color: "var(--lm-ink-72)", textDecoration: "none", fontSize: 15, fontWeight: 700 }}>Features</a>
          <a href="#journey" style={{ color: "var(--lm-ink-72)", textDecoration: "none", fontSize: 15, fontWeight: 700 }}>Workflow</a>
          <a href="#privacy" style={{ color: "var(--lm-ink-72)", textDecoration: "none", fontSize: 15, fontWeight: 700 }}>Privacy</a>
          <a href="#audience" style={{ color: "var(--lm-ink-72)", textDecoration: "none", fontSize: 15, fontWeight: 700 }}>For researchers</a>
        </nav>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <button type="button" className="lm-btn lm-btn--ghost" style={{ minHeight: 38, padding: "6px 10px" }} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} onClick={toggleTheme}>
            {dark ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <button type="button" className="lm-btn lm-btn--ghost lm-nav-signin" style={{ minHeight: 38, padding: "6px 14px", fontSize: 15 }} onClick={onSignIn}>Sign in</button>
          <button type="button" className="lm-btn lm-btn--primary" style={{ minHeight: 40, padding: "8px 18px", fontSize: 15 }} onClick={onBegin}>Begin a project</button>
        </div>
      </header>

      <main id="top">
        {/* 2. Hero */}
        <section style={{ padding: "148px 24px 0", maxWidth: 1200, margin: "0 auto", display: "grid", gap: 36 }}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 36, alignItems: "center" }}>
            <div style={{ display: "grid", gap: 20 }}>
              <span className="lm-pill lm-eyebrow" style={{ width: "fit-content" }}>Local-first · Human in control</span>
              <h1
                style={{
                  margin: 0,
                  fontFamily: "var(--font-display)",
                  fontOpticalSizing: "auto",
                  fontSize: "clamp(48px, 6.4vw, 80px)",
                  lineHeight: 1.05,
                  letterSpacing: "-0.025em",
                  fontWeight: 500,
                }}
              >
                {headlineWords.map((w, i) => (
                  <motion.span
                    key={w}
                    initial={reduceMotion ? false : { opacity: 0, y: 18 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: i * 0.12, duration: 0.48, ease: "easeOut" }}
                    style={{ display: "inline-block", marginRight: i === headlineWords.length - 1 ? 0 : "0.24em" }}
                  >
                    {w === "literature." ? <em style={{ fontStyle: "italic" }}>{w}</em> : w}
                  </motion.span>
                ))}
              </h1>
              <p style={{ margin: 0, fontFamily: "var(--font-sans)", fontSize: 18, lineHeight: 1.6, color: "var(--lm-ink-82)", maxWidth: 520 }}>
                {TAGLINE.replace("Illuminate the literature. ", "")}
              </p>
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                <button type="button" className="lm-btn lm-btn--primary" onClick={onBegin}>Begin a project</button>
                <a className="lm-btn" href="#journey">See how it works</a>
              </div>
            </div>

            <div className="lm-card lm-card--glow" style={{ minHeight: 340, display: "grid", placeItems: "center", padding: 12 }}>
              <LumineerErrorBoundary label="3D hero" fallback={<HeroFallback />}>
                {webgl && !reduceMotion ? (
                  <Suspense fallback={<HeroFallback />}>
                    <HeroLumenScene dark={dark} reduceMotion={reduceMotion} />
                  </Suspense>
                ) : (
                  <HeroFallback />
                )}
              </LumineerErrorBoundary>
            </div>
          </div>
          <LibraryShelfArt />
        </section>

        {/* 3. Audience strip */}
        <section id="audience" style={{ padding: "88px 24px", maxWidth: 1200, margin: "0 auto" }}>
          <h2 style={{ fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.02em", fontSize: "clamp(32px, 3.6vw, 44px)", margin: "0 0 28px" }}>Made for people who read for a living</h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 16 }}>
            {AUDIENCE.map(({ label, icon: IconComp, benefit }) => (
              <article key={label} className="lm-card" style={{ padding: 20, display: "grid", gap: 10 }}>
                <IconComp size={24} color="var(--lm-primary)" aria-hidden="true" />
                <h3 style={{ margin: 0, fontFamily: "var(--font-sans)", fontWeight: 600, fontSize: 16 }}>{label}</h3>
                <p style={{ margin: 0, fontFamily: "var(--font-sans)", fontSize: 14, lineHeight: 1.55, color: "var(--lm-ink-72)" }}>{benefit}</p>
              </article>
            ))}
          </div>
        </section>

        {/* 4. The Problem, Quietly */}
        <section style={{ padding: "76px 24px", maxWidth: 1080, margin: "0 auto" }}>
          <div className="lm-card" style={{ padding: "48px 32px", textAlign: "center", display: "grid", gap: 18 }}>
            <span className="lm-pill lm-eyebrow" style={{ margin: "0 auto" }}>The problem, quietly</span>
            <h2 style={{ margin: 0, fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.02em", fontSize: "clamp(30px, 3.6vw, 46px)" }}>
              Months of reading, reduced to a first draft you can trust.
            </h2>
            <p style={{ margin: "0 auto", maxWidth: 640, fontFamily: "var(--font-sans)", fontSize: 17, lineHeight: 1.6, color: "var(--lm-ink-82)" }}>
              {NAME} reduces the reading and synthesis burden across stacks of PDFs. It never replaces reading the cited papers, and every claim remains yours to review before submission.
            </p>
            <motion.div
              style={{ display: "flex", justifyContent: "center", gap: 14, flexWrap: "wrap", x: reduceMotion ? 0 : beamShift }}
              aria-hidden="true"
            >
              {[1, 2, 3, 4].map((n) => (
                <div key={n} className="lm-glass" style={{ width: 92, height: 118, borderRadius: 12, display: "grid", placeItems: "center", fontSize: 16, fontWeight: 700, color: "var(--lm-ink-72)" }}>
                  p. {n}
                </div>
              ))}
            </motion.div>
          </div>
        </section>

        {/* 5. The Journey */}
        <section id="journey" style={{ padding: "88px 24px", maxWidth: 1200, margin: "0 auto" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", gap: 16, flexWrap: "wrap", marginBottom: 32 }}>
            <div>
              <h2 style={{ margin: 0, fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.02em", fontSize: "clamp(32px, 3.8vw, 46px)" }}>Nine deliberate steps, eight human gates</h2>
              <p style={{ margin: "8px 0 0", fontFamily: "var(--font-sans)", fontSize: 17, color: "var(--lm-ink-72)" }}>Nothing moves past a checkpoint until you record a written decision.</p>
            </div>
            <span className="lm-pill lm-eyebrow">Checkpoints 1–8</span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(290px, 1fr))", gap: 18 }}>
            {JOURNEY_STEPS.map((st, idx) => (
              <article key={st.title} className="lm-card" style={{ display: "grid", gap: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span className="lm-pill lm-eyebrow">Step {idx + 1}</span>
                  {idx < 8 && (
                    <span className="lm-eyebrow" style={{ display: "inline-flex", alignItems: "center", gap: 5, color: "var(--lm-primary)" }}>
                      {idx < openGates ? <LockOpen size={14} aria-hidden="true" /> : <Lock size={14} aria-hidden="true" />}
                      Human decision
                    </span>
                  )}
                </div>
                <JourneyIllustration index={idx} />
                <h3 style={{ margin: 0, fontFamily: "var(--font-sans)", fontWeight: 600, fontSize: 17 }}>{st.title}</h3>
                <p style={{ margin: 0, fontFamily: "var(--font-sans)", fontSize: 14, lineHeight: 1.55, color: "var(--lm-ink-72)" }}>{st.desc}</p>
              </article>
            ))}
          </div>
        </section>

        {/* 6. Evidence-first interactive demo (Sample) */}
        <section id="evidence" style={{ padding: "80px 24px", maxWidth: 960, margin: "0 auto" }}>
          <div className="lm-card lm-card--glow" style={{ padding: 36, display: "grid", gap: 18 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
              <h2 style={{ margin: 0, fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.02em", fontSize: "clamp(28px, 3vw, 38px)" }}>Evidence-first citations</h2>
              <span className="lm-pill lm-eyebrow">Sample</span>
            </div>
            <p style={{ margin: 0, fontFamily: "var(--font-display)", fontSize: 21, lineHeight: 1.65 }}>
              Under replicated conditions, adaptive retrieval depth yielded 41.2 exact match on Natural Questions{" "}
              <button
                type="button"
                className="lm-pill lm-mono"
                style={{ cursor: "pointer", padding: "2px 10px", fontSize: 12, fontWeight: 600, background: "var(--lm-primary)", color: "var(--lm-on-primary)" }}
                onClick={() => setCiteOpen((v) => !v)}
                aria-expanded={citeOpen}
                aria-label="Inspect sample citation 1"
              >
                [1]
              </button>
              .
            </p>
            <p style={{ margin: 0, fontFamily: "var(--font-sans)", fontSize: 16, color: "var(--lm-ink-72)" }}>
              The model never writes citations; {NAME} resolves them from your papers.
            </p>
            {citeOpen && (
              <div className="lm-glass" style={{ borderRadius: 16, padding: 18, display: "grid", gap: 6 }} role="region" aria-label="Sample citation detail">
                <b className="lm-mono" style={{ fontSize: 12 }}>Sample paper: Replicating Adaptive Retrieval Depth (2025) · p. 1</b>
                <blockquote style={{ margin: 0, fontFamily: "var(--font-display)", fontSize: 17, lineHeight: 1.65, color: "var(--lm-ink)" }}>
                  “Under our replicated setup, Adaptive Retrieval obtains 41.2 exact match on Natural Questions, lower than previously reported.”
                </blockquote>
                <span className="lm-mono" style={{ fontSize: 12, color: "var(--lm-ink-56)" }}>Analytical estimate, not proof · Resolved from stored PDF text</span>
              </div>
            )}
          </div>
        </section>

        {/* 7. You stay in control */}
        <section style={{ padding: "80px 24px", maxWidth: 1120, margin: "0 auto" }}>
          <h2 style={{ margin: "0 0 10px", fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.02em", fontSize: "clamp(30px, 3.4vw, 42px)" }}>You stay in control</h2>
          <p style={{ margin: "0 0 24px", fontFamily: "var(--font-sans)", fontSize: 17, lineHeight: 1.6, color: "var(--lm-ink-82)", maxWidth: 720 }}>
            Every AI-drafted paragraph requires your acceptance, editing, or rejection before entering the manuscript. The Authorship Ledger records origin and exports an AI-use disclosure statement.
          </p>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 12 }}>
            {CHECKPOINTS.map((cp, i) => {
              const unlocked = i < openGates;
              return (
                <button
                  key={cp}
                  type="button"
                  className="lm-card"
                  style={{ padding: 16, textAlign: "left", cursor: "pointer", display: "flex", alignItems: "center", gap: 10 }}
                  onClick={() => setOpenGates(i + 1)}
                >
                  {unlocked ? <LockOpen size={18} color="var(--lm-primary)" aria-hidden="true" /> : <Lock size={18} color="var(--lm-ink-72)" aria-hidden="true" />}
                  <span>
                    <b className="lm-eyebrow" style={{ display: "block", color: "var(--lm-primary)" }}>Gate {i + 1}</b>
                    <span style={{ fontFamily: "var(--font-sans)", fontSize: 14, color: "var(--lm-ink)" }}>{cp}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </section>

        {/* 8. Private by default */}
        <section id="privacy" style={{ padding: "80px 24px", maxWidth: 1040, margin: "0 auto" }}>
          <div className="lm-card" style={{ padding: 32, display: "grid", gap: 18 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <ShieldCheck size={24} color="var(--lm-primary)" aria-hidden="true" />
              <h2 style={{ margin: 0, fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.02em", fontSize: "clamp(28px, 3vw, 40px)" }}>Private by default</h2>
            </div>
            <p style={{ margin: 0, fontSize: 17, color: "var(--lm-ink-72)" }}>
              By default, zero paper text leaves your computer. Three separate opt-ins control external connections (preview below; live switches live in Settings).
            </p>
            {([
              ["cloud", "Cloud LLM (Gemini)", "Off by default. When enabled, tasks routed to Gemini send retrieved paper excerpts to Google unless a project is marked local-only."],
              ["discovery", "Online discovery", "Off by default. Sends short queries only (<=100 chars) to OpenAlex, Semantic Scholar, and arXiv, saving a search receipt each run."],
              ["pdf", "Open-access PDF fetching", "Off by default. HTTPS allowlisted open-access hosts only, with SSRF IP blocking, size limits, and PDF magic-byte verification."],
            ] as const).map(([key, title, desc]) => (
              <div key={key} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16, borderTop: "1px solid var(--lm-border)", paddingTop: 14 }}>
                <div>
                  <b style={{ fontSize: 17 }}>{title}</b>
                  <p style={{ margin: "4px 0 0", fontSize: 15, color: "var(--lm-ink-72)" }}>{desc}</p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={privacySwitches[key]}
                  aria-label={`${title} preview toggle`}
                  className={`lm-btn ${privacySwitches[key] ? "lm-btn--primary" : ""}`}
                  style={{ minWidth: 74, minHeight: 38, padding: "6px 12px", fontSize: 14 }}
                  onClick={() => setPrivacySwitches((p) => ({ ...p, [key]: !p[key] }))}
                >
                  {privacySwitches[key] ? "On" : "Off"}
                </button>
              </div>
            ))}
          </div>
        </section>

        {/* 9. Interactive Literature Graph preview */}
        <section style={{ padding: "80px 24px", maxWidth: 1120, margin: "0 auto" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12, marginBottom: 18 }}>
            <h2 style={{ margin: 0, fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.02em", fontSize: "clamp(28px, 3vw, 40px)" }}>Explore the literature graph</h2>
            <span className="lm-pill lm-eyebrow"><Compass size={14} aria-hidden="true" /> Sample graph</span>
          </div>
          <div className="lm-bento">
            <div className="lm-card lm-span-7" style={{ minHeight: 320, padding: 14 }}>
              <LumineerErrorBoundary label="Sample graph" fallback={<SampleGraph2D onSelect={setSampleEdge} />}>
                {webgl && !reduceMotion ? (
                  <Suspense fallback={<SampleGraph2D onSelect={setSampleEdge} />}>
                    <Graph3D nodes={SAMPLE_NODES} edges={SAMPLE_EDGES} dark={dark} reduceMotion={reduceMotion} onSelectEdge={setSampleEdge} height={290} />
                  </Suspense>
                ) : (
                  <SampleGraph2D onSelect={setSampleEdge} />
                )}
              </LumineerErrorBoundary>
            </div>
            <div className="lm-card lm-span-5" style={{ display: "grid", gap: 10, alignContent: "start" }}>
              <span className="lm-pill lm-eyebrow">Selected edge · {sampleEdge.relation}</span>
              <blockquote style={{ margin: 0, fontFamily: "var(--font-display)", fontSize: 18, lineHeight: 1.6 }}>“{sampleEdge.quote}”</blockquote>
              <span className="lm-mono" style={{ fontSize: 12, color: "var(--lm-ink-72)" }}>Page {sampleEdge.page ?? 1} · Sample evidence</span>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
                {SAMPLE_EDGES.map((e) => (
                  <button key={e.id} type="button" className="lm-btn" style={{ minHeight: 36, padding: "4px 12px", fontSize: 14 }} onClick={() => setSampleEdge(e)}>
                    {e.relation}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 10. Closing CTA & Giant Wordmark Footer */}
        <section style={{ padding: "88px 24px 0", textAlign: "center" }}>
          <h2 style={{ margin: "0 0 12px", fontFamily: "var(--font-display)", fontWeight: 500, letterSpacing: "-0.025em", fontSize: "clamp(34px, 4.2vw, 56px)" }}>Ready to read with clarity?</h2>
          <p style={{ margin: "0 auto 24px", maxWidth: 560, fontFamily: "var(--font-sans)", fontSize: 17, lineHeight: 1.6, color: "var(--lm-ink-82)" }}>
            Start a local workspace on your own machine. No account or cloud key required.
          </p>
          <button type="button" className="lm-btn lm-btn--primary" onClick={onBegin}>Open {NAME}</button>
        </section>
      </main>

      <footer style={{ marginTop: 64, paddingTop: 28, overflow: "hidden" }}>
        <div style={{ maxWidth: 1120, margin: "0 auto", padding: "0 24px 16px", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 14, fontSize: 15, color: "var(--lm-ink-72)" }}>
          <span>{NAME} — Local-first scholarly research companion</span>
          <div style={{ display: "flex", gap: 18, flexWrap: "wrap" }}>
            <a href="#evidence" style={{ color: "var(--lm-ink-72)", textDecoration: "none" }}>Documentation</a>
            <a href="#privacy" style={{ color: "var(--lm-ink-72)", textDecoration: "none" }}>Privacy</a>
            <a href="#audience" style={{ color: "var(--lm-ink-72)", textDecoration: "none" }}>Licences</a>
            <button type="button" className="lm-btn lm-btn--ghost" style={{ minHeight: 28, padding: 0, fontSize: 15 }} onClick={onSignIn}>Sign in</button>
          </div>
        </div>
        <p className="lm-wordmark-huge" aria-hidden="true">{NAME}</p>
      </footer>
    </div>
  );
}

function HeroFallback() {
  return (
    <svg viewBox="0 0 360 300" fill="none" aria-hidden="true" style={{ width: "100%", maxWidth: 340, height: "auto" }}>
      <circle cx="180" cy="145" r="95" fill="var(--lm-soft)" fillOpacity="0.65" />
      <circle cx="180" cy="145" r="56" fill="var(--lm-primary)" fillOpacity="0.72" />
      <ellipse cx="180" cy="145" rx="124" ry="38" transform="rotate(-18 180 145)" stroke="var(--lm-ink)" strokeWidth="2" strokeOpacity="0.5" />
      <rect x="78" y="195" width="70" height="50" rx="6" fill="var(--lm-surface)" stroke="var(--lm-ink)" strokeWidth="1.5" opacity="0.85" />
      <rect x="216" y="68" width="68" height="48" rx="6" fill="var(--lm-surface)" stroke="var(--lm-ink)" strokeWidth="1.5" opacity="0.85" />
      <circle cx="235" cy="95" r="5" fill="var(--lm-primary)" />
      <circle cx="122" cy="112" r="4" fill="var(--lm-ink)" />
    </svg>
  );
}

function SampleGraph2D({ onSelect }: { onSelect: (e: Graph3DEdge) => void }) {
  return (
    <svg viewBox="0 0 480 260" role="img" aria-label="Sample literature graph" style={{ width: "100%", height: "auto", display: "block" }}>
      {[
        [110, 80, 240, 120, SAMPLE_EDGES[0]],
        [240, 120, 355, 70, SAMPLE_EDGES[1]],
        [110, 80, 355, 70, SAMPLE_EDGES[2]],
        [160, 200, 350, 195, SAMPLE_EDGES[3]],
        [240, 120, 350, 195, SAMPLE_EDGES[4]],
      ].map(([x1, y1, x2, y2, edge]) => {
        const ed = edge as Graph3DEdge;
        return (
          <line
            key={ed.id}
            x1={x1 as number} y1={y1 as number} x2={x2 as number} y2={y2 as number}
            stroke="var(--lm-primary)" strokeWidth="2.5" strokeOpacity="0.65"
            style={{ cursor: "pointer" }} onClick={() => onSelect(ed)}
          />
        );
      })}
      {[
        [110, 80, "Replication 2025"],
        [240, 120, "Retrieval 2024"],
        [160, 200, "Position 2024"],
        [355, 70, "Natural Q"],
        [350, 195, "Precision"],
      ].map(([cx, cy, label]) => (
        <g key={String(label)} transform={`translate(${cx},${cy})`}>
          <circle r="13" fill="var(--lm-primary)" />
          <text x="0" y="29" textAnchor="middle" fontSize="14" fill="var(--lm-ink)">{String(label)}</text>
        </g>
      ))}
    </svg>
  );
}
