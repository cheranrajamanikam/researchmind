import { lazy, Suspense, useEffect } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { useApp } from "@/context/AppContext";
import { FirstRun, SignIn, Unreachable } from "@/pages/Login";
import { LumineerErrorBoundary } from "./components/LumineerErrorBoundary";
import { LmLoading } from "./components/States";
import "./theme/fonts";

const LandingPage = lazy(() => import("./landing/LandingPage"));
const LumineerShell = lazy(() => import("./shell/LumineerShell"));
const Dashboard = lazy(() => import("./dashboard/Dashboard"));

import Overview from "@/pages/Overview";
import Library from "@/pages/Library";
import Upload from "@/pages/Upload";
import Viewer from "@/pages/Viewer";
import Search from "@/pages/Search";
import { ProjectDetail, Projects } from "@/pages/Projects";
import { ThreadDetail, Threads } from "@/pages/Threads";
import Settings from "@/pages/Settings";
import Evaluation from "@/pages/Evaluation";
import FindReferences from "@/pages/FindReferences";
import ReadingList from "@/pages/ReadingList";
import { ReceiptDetail, Receipts } from "@/pages/Receipts";
import ExtractionReview from "@/pages/ExtractionReview";
import PaperDiff from "@/pages/PaperDiff";
import Contradictions from "@/pages/Contradictions";
import NumericConsistency from "@/pages/NumericConsistency";
import Reproducibility from "@/pages/Reproducibility";
import Overclaim from "@/pages/Overclaim";
import CitationAudit from "@/pages/CitationAudit";
import PriorWork from "@/pages/PriorWork";
import GapMap from "@/pages/GapMap";
import PredictionGate from "@/pages/PredictionGate";
import DecisionLog from "@/pages/DecisionLog";
import Provenance from "@/pages/Provenance";
import Workflow from "@/pages/Workflow";
import ResearchBrief from "@/pages/ResearchBrief";
import Topics from "@/pages/Topics";
import SurveyPipeline from "@/pages/SurveyPipeline";
import LiteratureGraph from "@/pages/LiteratureGraph";
import Manuscript from "@/pages/Manuscript";
import Diagnostics from "@/pages/Diagnostics";

export default function LumineerRoot() {
  const { phase, dark } = useApp();
  const nav = useNavigate();

  useEffect(() => {
    const el = document.documentElement;
    el.classList.add("lm");
    el.classList.toggle("lm-dark", dark);
  }, [dark]);

  if (phase === "unreachable") return <Unreachable />;
  if (phase === "setup") {
    return (
      <Routes>
        <Route path="/setup" element={<FirstRun />} />
        <Route path="/login" element={<FirstRun />} />
        <Route
          path="*"
          element={
            <LumineerErrorBoundary label="Landing page">
              <Suspense fallback={<LmLoading label="Loading Lumineer…" />}>
                <LandingPage onBegin={() => nav("/setup")} onSignIn={() => nav("/setup")} />
              </Suspense>
            </LumineerErrorBoundary>
          }
        />
      </Routes>
    );
  }
  if (phase === "login") {
    return (
      <Routes>
        <Route path="/login" element={<SignIn />} />
        <Route
          path="*"
          element={
            <LumineerErrorBoundary label="Landing page">
              <Suspense fallback={<LmLoading label="Loading Lumineer…" />}>
                <LandingPage onBegin={() => nav("/login")} onSignIn={() => nav("/login")} />
              </Suspense>
            </LumineerErrorBoundary>
          }
        />
      </Routes>
    );
  }

  return (
    <LumineerErrorBoundary label="Lumineer workspace">
      <Suspense fallback={<LmLoading label="Loading Lumineer…" />}>
        <Routes>
          <Route path="landing" element={<LandingPage onBegin={() => nav("/dashboard")} onSignIn={() => nav("/dashboard")} />} />
          <Route element={<LumineerShell />}>
            <Route index element={<Dashboard />} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="overview" element={<Overview />} />
            <Route path="workflow" element={<Workflow />} />
            <Route path="brief" element={<ResearchBrief />} />
            <Route path="topics" element={<Topics />} />
            <Route path="survey" element={<SurveyPipeline />} />
            <Route path="graph" element={<LiteratureGraph />} />
            <Route path="manuscript" element={<Manuscript />} />
            <Route path="diagnostics" element={<Diagnostics />} />
            <Route path="papers" element={<Library />} />
            <Route path="papers/:id" element={<Viewer />} />
            <Route path="upload" element={<Upload />} />
            <Route path="search" element={<Search />} />
            <Route path="projects" element={<Projects />} />
            <Route path="projects/:id" element={<ProjectDetail />} />
            <Route path="threads" element={<Threads />} />
            <Route path="threads/:id" element={<ThreadDetail />} />
            <Route path="evaluation" element={<Evaluation />} />
            <Route path="references" element={<FindReferences />} />
            <Route path="reading" element={<ReadingList />} />
            <Route path="receipts" element={<Receipts />} />
            <Route path="receipts/:id" element={<ReceiptDetail />} />
            <Route path="extraction" element={<ExtractionReview />} />
            <Route path="diff" element={<PaperDiff />} />
            <Route path="contradictions" element={<Contradictions />} />
            <Route path="numeric" element={<NumericConsistency />} />
            <Route path="reproducibility" element={<Reproducibility />} />
            <Route path="overclaim" element={<Overclaim />} />
            <Route path="audit" element={<CitationAudit />} />
            <Route path="prior-work" element={<PriorWork />} />
            <Route path="gaps" element={<GapMap />} />
            <Route path="prediction" element={<PredictionGate />} />
            <Route path="decisions" element={<DecisionLog />} />
            <Route path="provenance" element={<Provenance />} />
            <Route path="settings" element={<Settings />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Route>
        </Routes>
      </Suspense>
    </LumineerErrorBoundary>
  );
}
