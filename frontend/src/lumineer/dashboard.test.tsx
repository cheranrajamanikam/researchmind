import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BrowserRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppProvider } from "@/context/AppContext";
import { EvidenceProvider } from "@/context/EvidenceContext";
import Dashboard from "./dashboard/Dashboard";

const mockResponses: Record<string, unknown> = {
  "GET /auth/status": { setup_required: false, user_name: "Ada" },
  "GET /auth/me": { name: "Ada" },
  "GET /projects": [{ id: 1, name: "Survey Project", question: "Q", think_first: false, local_only: true, workflow_state: "brief_confirmed", workflow_version: 2, paper_count: 4, thread_count: 0, created_at: "", updated_at: "" }],
  "GET /settings": { llm_provider: "ollama", task_providers: {}, ollama_url: "", answer_model: "qwen2.5:7b", embed_model: "nomic-embed-text", gemini_model: "", gemini_embed_model: "", cloud_enabled: false, online_discovery: false, pdf_fetch: false, contact_email: "", debug_log_prompts: false, think_first_default: false, tolerance: 5, allow_fallback_to_local: true },
  "GET /system/ollama": { url: "", reachable: false, version: null, models: [], answer_model: "", embed_model: "", answer_model_installed: false, embed_model_installed: false, error: "" },
  "GET /jobs?project_id=1": [],
  "GET /projects/1/overview": {
    project: { id: 1, name: "Survey Project", question: "Q", think_first: false },
    stats: { papers: 4, pages: 12, fields_extracted: 30, awaiting_review: 5 },
    index: { chunks: 24, embedded: 24 },
    extraction_health: { agree: 15, verify: 5, confirmed: 5, not_reported: 5 },
    jobs: [], recent_papers: [], recent_thread: null, alerts: [], contradictions: [], contradiction_total: 2,
    reading: [], evaluation: [], gaps: [{ n: 1, label: "robustness", paper_count: 2, statement_count: 3 }],
    privacy: { online_discovery: false, answer_model: "qwen2.5:7b", embed_model: "nomic-embed-text" },
  },
  "GET /projects/1/workflow": {
    project_id: 1, state: "brief_confirmed", version: 2, next_checkpoint: "topic_selected",
    checkpoints: [
      { key: "brief_confirmed", order: 1, label: "Confirm Brief", description: "", artifact_type: "research_brief", from_state: "draft_brief", to_state: "brief_confirmed", status: "completed", decision_id: 1, completed_at: "", actor: "Ada", artifact_version: 1, rationale: "ok" },
      { key: "topic_selected", order: 2, label: "Select Topic", description: "", artifact_type: "topic_candidate", from_state: "brief_confirmed", to_state: "topic_selected", status: "available", decision_id: null, completed_at: null, actor: null, artifact_version: null, rationale: "" },
    ],
    transitions: [],
  },
  "GET /projects/1/graph": { nodes: [], edges: [], clusters: [], seminal: [] },
  "POST /projects/1/decisions": { id: 99, title: "ok" },
};

beforeEach(() => {
  localStorage.setItem("rm_token", "tok");
  window.__LM_DISABLE_WEBGL__ = true;
});

afterEach(() => {
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe("Lumineer bento dashboard", () => {
  it("renders real API counts and logs decision only when user clicks Accept", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).replace(/^.*\/api/, "");
      const key = `${init?.method ?? "GET"} ${path}`;
      if (key in mockResponses) return new Response(JSON.stringify(mockResponses[key]), { status: 200 });
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <BrowserRouter>
        <AppProvider>
          <EvidenceProvider>
            <Dashboard />
          </EvidenceProvider>
        </AppProvider>
      </BrowserRouter>,
    );

    expect(await screen.findByText("Research overview")).toBeInTheDocument();
    expect(screen.getByText("30")).toBeInTheDocument(); // fields_extracted
    expect(screen.getByText("80%")).toBeInTheDocument(); // (15+5)/(15+5+5)
    expect(screen.getByText("1/2")).toBeInTheDocument(); // stage progress

    // Accept calls POST /projects/1/decisions
    const acceptBtns = screen.getAllByRole("button", { name: "Accept" });
    await userEvent.click(acceptBtns[0]);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/projects/1/decisions"),
        expect.objectContaining({ method: "POST" }),
      );
    });
  });
});
