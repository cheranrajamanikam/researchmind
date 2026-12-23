import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BASELINE_DIR = path.resolve(__dirname, "../../docs/ui/baseline/screenshots");

const ALL_STATIC_ROUTES: [string, string][] = [
  ["overview", "/"],
  ["workflow", "/workflow"],
  ["brief", "/brief"],
  ["topics", "/topics"],
  ["survey", "/survey"],
  ["graph", "/graph"],
  ["manuscript", "/manuscript"],
  ["papers", "/papers"],
  ["upload", "/upload"],
  ["search", "/search"],
  ["projects", "/projects"],
  ["threads", "/threads"],
  ["evaluation", "/evaluation"],
  ["extraction", "/extraction"],
  ["diff", "/diff"],
  ["contradictions", "/contradictions"],
  ["references", "/references"],
  ["reading", "/reading"],
  ["receipts", "/receipts"],
  ["prior-work", "/prior-work"],
  ["gaps", "/gaps"],
  ["numeric", "/numeric"],
  ["reproducibility", "/reproducibility"],
  ["overclaim", "/overclaim"],
  ["audit", "/audit"],
  ["prediction", "/prediction"],
  ["decisions", "/decisions"],
  ["provenance", "/provenance"],
  ["diagnostics", "/diagnostics"],
  ["settings", "/settings"],
];

async function ensureAuthed(page: Page): Promise<string> {
  const status = await page.request.get("/api/auth/status").then((r) => r.json());
  let token: string;
  if (status.setup_required) {
    const res = await page.request.post("/api/auth/setup", {
      data: { name: "E2E Researcher", password: "correct horse battery" },
    });
    expect(res.ok()).toBeTruthy();
    token = (await res.json()).token;
  } else {
    const res = await page.request.post("/api/auth/login", {
      data: { password: "correct horse battery" },
    });
    expect(res.ok()).toBeTruthy();
    token = (await res.json()).token;
  }
  await page.addInitScript((t: string) => {
    window.localStorage.setItem("rm_token", t);
    window.localStorage.setItem("rm_ui_mode", "legacy");
  }, token);
  return token;
}

test.describe("legacy UI baseline & parity oracle", () => {
  test("zero third-party requests, all routes render, legacy journey passes", async ({ page }) => {
    const externalRequests: string[] = [];
    const consoleErrors: string[] = [];
    page.on("request", (req) => {
      const url = req.url();
      if (/^https?:\/\//.test(url) && !url.startsWith("http://127.0.0.1")) {
        externalRequests.push(url);
      }
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    const token = await ensureAuthed(page);
    const authHeaders = { Authorization: `Bearer ${token}` };

    // Ensure a sample project with 4 synthetic PDFs exists
    const projects = await page.request.get("/api/projects", { headers: authHeaders }).then((r) => r.json());
    let projectId: number;
    const sample = projects.find((p: { name: string }) => p.name.includes("Sample RAG Survey"));
    if (sample) {
      projectId = sample.id;
    } else {
      const created = await page.request.post("/api/onboarding/sample-project", { headers: authHeaders });
      expect(created.ok()).toBeTruthy();
      projectId = (await created.json()).project_id;
    }
    await page.addInitScript((pid: number) => {
      window.localStorage.setItem("rm_project", String(pid));
    }, projectId);

    // Optional baseline screenshot capture (when CAPTURE_BASELINE=1)
    const captureBaseline = process.env.CAPTURE_BASELINE === "1";
    if (captureBaseline) {
      fs.mkdirSync(BASELINE_DIR, { recursive: true });
    }

    for (const [slug, route] of ALL_STATIC_ROUTES) {
      await page.goto(route, { waitUntil: "domcontentloaded" });
      await expect(page.locator("#main")).toBeVisible();
      await page.waitForTimeout(350);
      if (captureBaseline) {
        await page.screenshot({ path: path.join(BASELINE_DIR, `${slug}.png`), animations: "disabled" });
      }
    }

    // Legacy workflow oracle: confirm CP1 (Brief) -> generate & select CP2 (Topic) -> verify Decision Log
    await page.goto("/brief", { waitUntil: "domcontentloaded" });
    const csBtn = page.getByRole("button", { name: "Computer Science & AI" });
    await expect(csBtn).toBeVisible();
    await csBtn.click();
    await page.getByRole("button", { name: "Continue" }).click();
    await expect(page.getByRole("button", { name: "Skip this level" }).first()).toBeVisible();
    for (let i = 0; i < 3; i++) {
      await page.getByRole("button", { name: "Skip this level" }).first().click();
    }
    await page.getByRole("button", { name: "Continue" }).click();
    await page.getByRole("button", { name: "Review brief" }).click();
    await page.getByPlaceholder(/Why is this scope ready/i).fill("Legacy oracle brief confirmation.");
    await page.getByRole("button", { name: /Confirm brief/i }).click();
    await page.waitForURL("**/topics");

    const wfAfter1 = await page.request
      .get(`/api/projects/${projectId}/workflow`, { headers: authHeaders })
      .then((r) => r.json());
    expect(["brief_confirmed", "topic_selected", "search_plan_approved", "screening_complete", "corpus_frozen", "extraction_reviewed", "outline_approved", "survey_accepted"]).toContain(wfAfter1.state);

    // Ensure topics generated & CP2 selected
    const genBtn = page.getByRole("button", { name: /Generate candidates/i }).first();
    await expect(genBtn).toBeVisible();
    await genBtn.click();
    const selectBtn = page.getByRole("button", { name: /Select this topic/i }).first();
    await expect(selectBtn).toBeVisible();
    await selectBtn.click();
    await page.getByPlaceholder(/Why are you choosing/i).fill("Legacy oracle topic selection.");
    await page.getByRole("button", { name: /Record Checkpoint 2/i }).click();
    await page.waitForURL("**/survey");

    const decisions = await page.request
      .get(`/api/projects/${projectId}/decisions`, { headers: authHeaders })
      .then((r) => r.json());
    expect(decisions.length).toBeGreaterThanOrEqual(2);
    expect(decisions.some((d: { title: string }) => d.title.includes("Checkpoint 1"))).toBeTruthy();
    expect(decisions.some((d: { title: string }) => d.title.includes("Checkpoint 2"))).toBeTruthy();

    await page.goto("/decisions", { waitUntil: "domcontentloaded" });
    await expect(page.getByText(/Checkpoint 1/i).first()).toBeVisible();
    await expect(page.getByText(/Checkpoint 2/i).first()).toBeVisible();

    // Dynamic routes smoke check
    const papers = await page.request.get(`/api/papers?project_id=${projectId}`, { headers: authHeaders }).then((r) => r.json());
    if (papers.length > 0) {
      await page.goto(`/papers/${papers[0].id}`, { waitUntil: "domcontentloaded" });
      await expect(page.locator("#main")).toBeVisible();
    }
    await page.goto(`/projects/${projectId}`, { waitUntil: "domcontentloaded" });
    await expect(page.locator("#main")).toBeVisible();

    expect(externalRequests).toEqual([]);
    // Ignore expected favicon/ollama 404/offline network noise if any, check for uncaught JS errors
    const fatalConsole = consoleErrors.filter((e) => !e.includes("19999") && !e.includes("11434"));
    expect(fatalConsole).toEqual([]);
  });
});
