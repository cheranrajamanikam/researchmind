import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SHOT_DIR = path.resolve(__dirname, "../../docs/ui/screenshots");
const PERF_FILE = path.resolve(__dirname, "../test-results/lumineer-perf.json");

const ALL_STATIC_ROUTES: [string, string][] = [
  ["dashboard", "/dashboard"],
  ["overview", "/overview"],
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
  if (status.setup_required) {
    const res = await page.request.post("/api/auth/setup", {
      data: { name: "E2E Researcher", password: "correct horse battery" },
    });
    expect(res.ok()).toBeTruthy();
    return (await res.json()).token;
  }
  const res = await page.request.post("/api/auth/login", {
    data: { password: "correct horse battery" },
  });
  expect(res.ok()).toBeTruthy();
  return (await res.json()).token;
}

function filterFatalConsole(errors: string[]): string[] {
  return errors.filter(
    (e) =>
      !e.includes("19999") &&
      !e.includes("11434") &&
      !e.includes("WebGL") &&
      !e.includes("Failed to load resource: net::ERR_FAILED"),
  );
}

test.describe("Lumineer editorial UI, landing, dashboard, a11y, fault & soak", () => {
  test("landing page: responsive screenshots, fonts, privacy, WebGL fallback, reduced motion, a11y, LCP/CLS", async ({ page }) => {
    fs.mkdirSync(SHOT_DIR, { recursive: true });
    fs.mkdirSync(path.dirname(PERF_FILE), { recursive: true });

    const externalRequests: string[] = [];
    const r3fRequests: string[] = [];
    const consoleErrors: string[] = [];

    page.on("request", (req) => {
      const url = req.url();
      if (/^https?:\/\//.test(url) && !url.startsWith("http://127.0.0.1") && !url.startsWith("http://localhost")) {
        externalRequests.push(url);
      }
      if (url.includes("react-three-fiber")) {
        r3fRequests.push(url);
      }
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    await page.addInitScript(() => {
      window.localStorage.removeItem("rm_token");
      window.localStorage.setItem("rm_ui_mode", "lumineer");
      window.localStorage.setItem("rm_theme", "light");
      window.localStorage.setItem("rm_reduce_motion", "false");
      window.__LM_DISABLE_WEBGL__ = true;

      const win = window as unknown as { __lmLcp?: number; __lmCls?: number };
      win.__lmLcp = 0;
      win.__lmCls = 0;
      try {
        new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            win.__lmLcp = Math.max(win.__lmLcp ?? 0, entry.startTime);
          }
        }).observe({ type: "largest-contentful-paint", buffered: true });
      } catch { /* ignore unsupported */ }
      try {
        new PerformanceObserver((list) => {
          for (const entry of list.getEntries() as (PerformanceEntry & { hadRecentInput?: boolean; value?: number })[]) {
            if (!entry.hadRecentInput) {
              win.__lmCls = (win.__lmCls ?? 0) + (entry.value ?? 0);
            }
          }
        }).observe({ type: "layout-shift", buffered: true });
      } catch { /* ignore unsupported */ }
    });

    // Make sure user exists so setup/login shows LandingPage at "/"
    await ensureAuthed(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Illuminate");
    await page.waitForTimeout(700);

    // Measure LCP & CLS on 1440x900 light
    const landingPerf = await page.evaluate(() => {
      const win = window as unknown as { __lmLcp?: number; __lmCls?: number };
      return {
        lcp_ms: Math.round((win.__lmLcp ?? 0) * 100) / 100,
        cls: Math.round((win.__lmCls ?? 0) * 10000) / 10000,
      };
    });

    // Typography guard: Newsreader display, Plus Jakarta Sans UI/body, IBM Plex Mono eyebrow, >= 12px
    const typo = await page.evaluate(() => {
      const bodyFont = getComputedStyle(document.body).fontFamily;
      const h1Font = getComputedStyle(document.querySelector("h1")!).fontFamily;
      const eyebrow = Array.from(document.querySelectorAll("span")).find((el) =>
        (el.textContent ?? "").includes("Local-first"),
      );
      const eyebrowFont = eyebrow ? getComputedStyle(eyebrow).fontFamily : "";
      const footerFont = getComputedStyle(document.querySelector(".lm-wordmark-huge")!).fontFamily;
      const smallNodes: string[] = [];
      for (const el of document.querySelectorAll("main p, main a, main button, main span, main h1, main h2, main h3, footer a, footer span")) {
        const rect = el.getBoundingClientRect();
        if (rect.width === 0 || rect.height === 0) continue;
        const txt = (el.textContent ?? "").trim();
        if (!txt) continue;
        const sz = parseFloat(getComputedStyle(el).fontSize);
        if (sz < 12) smallNodes.push(`${el.tagName} (${sz}px): ${txt.slice(0, 30)}`);
      }
      return { bodyFont, h1Font, eyebrowFont, footerFont, smallNodes };
    });
    expect(typo.h1Font).toMatch(/Newsreader/i);
    expect(typo.footerFont).toMatch(/Newsreader/i);
    expect(typo.bodyFont).toMatch(/Plus Jakarta Sans/i);
    expect(typo.eyebrowFont).toMatch(/IBM Plex Mono/i);
    expect(typo.bodyFont).not.toMatch(/Bradley Hand|Kalam/i);
    expect(typo.h1Font).not.toMatch(/Bradley Hand|Kalam/i);
    expect(typo.smallNodes).toEqual([]);

    // Copy honesty & interactive sample citation & default-off privacy preview switches
    const bodyText = await page.evaluate(() => document.body.textContent ?? "");
    expect(bodyText).not.toMatch(/trusted by|testimonials|awards/i);
    await page.getByRole("button", { name: /inspect sample citation 1/i }).click();
    await expect(page.getByRole("region", { name: /sample citation detail/i })).toBeVisible();
    const switches = page.getByRole("switch");
    const switchCount = await switches.count();
    expect(switchCount).toBe(3);
    for (let i = 0; i < switchCount; i++) {
      await expect(switches.nth(i)).toHaveAttribute("aria-checked", "false");
    }

    // Close citation detail before screenshots
    await page.getByRole("button", { name: /inspect sample citation 1/i }).click();
    await page.waitForTimeout(200);

    // Responsive screenshots in light & dark themes + zero horizontal scroll check
    const viewports: [number, number][] = [
      [1440, 900],
      [1280, 800],
      [768, 1024],
      [390, 844],
    ];
    for (const theme of ["light", "dark"] as const) {
      await page.evaluate((th) => {
        window.localStorage.setItem("rm_theme", th);
        document.documentElement.classList.toggle("lm-dark", th === "dark");
        document.documentElement.classList.toggle("dark", th === "dark");
      }, theme);
      for (const [w, h] of viewports) {
        await page.setViewportSize({ width: w, height: h });
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(250);
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        expect(overflow, `Horizontal overflow at ${w}x${h} (${theme})`).toBeLessThanOrEqual(1);
        await page.screenshot({ path: path.join(SHOT_DIR, `landing-${w}x${h}-${theme}.png`), animations: "disabled" });
      }
    }

    // Axe accessibility checks in light & dark at 1440x900
    await page.setViewportSize({ width: 1440, height: 900 });
    for (const theme of ["light", "dark"] as const) {
      await page.evaluate((th) => {
        document.documentElement.classList.toggle("lm-dark", th === "dark");
        document.documentElement.classList.toggle("dark", th === "dark");
      }, theme);
      await page.waitForTimeout(200);
      const axe = await new AxeBuilder({ page }).analyze();
      const severe = axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
      expect(severe, `Landing axe violations (${theme}): ${JSON.stringify(severe.map((s) => ({ id: s.id, impact: s.impact, nodes: s.nodes.length })))}`).toEqual([]);
    }

    // Reduced-motion mode keeps content readable
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.addInitScript(() => { window.localStorage.setItem("rm_reduce_motion", "true"); });
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.locator("html")).toHaveClass(/lm-reduce-motion/);

    // Verify WebGL-off prevented loading react-three-fiber chunk & zero external requests
    expect(r3fRequests).toEqual([]);
    expect(externalRequests).toEqual([]);
    expect(filterFatalConsole(consoleErrors)).toEqual([]);

    const prevPerf = fs.existsSync(PERF_FILE) ? JSON.parse(fs.readFileSync(PERF_FILE, "utf8")) : {};
    fs.writeFileSync(PERF_FILE, JSON.stringify({ ...prevPerf, landing: landingPerf }, null, 2));
  });

  test("dashboard, all routes, Lumineer journey, legacy isolation, faults, and mode-toggle soak", async ({ page }) => {
    const externalRequests: string[] = [];
    const legacyR3fRequests: string[] = [];
    const consoleErrors: string[] = [];

    const token = await ensureAuthed(page);
    const authHeaders = { Authorization: `Bearer ${token}` };

    // Create sample project for dashboard data parity
    const projects = await page.request.get("/api/projects", { headers: authHeaders }).then((r) => r.json());
    let sampleId: number;
    const existingSample = projects.find((p: { name: string }) => p.name.includes("Sample RAG Survey"));
    if (existingSample) {
      sampleId = existingSample.id;
    } else {
      const created = await page.request.post("/api/onboarding/sample-project", { headers: authHeaders });
      expect(created.ok()).toBeTruthy();
      sampleId = (await created.json()).project_id;
    }

    // Check legacy mode does NOT load react-three-fiber chunk
    page.on("request", (req) => {
      const url = req.url();
      if (/^https?:\/\//.test(url) && !url.startsWith("http://127.0.0.1") && !url.startsWith("http://localhost")) {
        externalRequests.push(url);
      }
      if (url.includes("react-three-fiber")) {
        legacyR3fRequests.push(url);
      }
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    // 1) Verify legacy mode does NOT load react-three-fiber chunk
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await page.evaluate(({ t, pid }: { t: string; pid: number }) => {
      window.localStorage.setItem("rm_token", t);
      window.localStorage.setItem("rm_project", String(pid));
      window.localStorage.setItem("rm_ui_mode", "legacy");
      window.__LM_DISABLE_WEBGL__ = true;
    }, { t: token, pid: sampleId });
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(page.locator("#main")).toBeVisible();
    await page.waitForTimeout(300);
    expect(legacyR3fRequests).toEqual([]);

    // 2) Switch to Lumineer mode (no sticky addInitScript so soak test genuinely toggles!)
    await page.evaluate(() => {
      window.localStorage.setItem("rm_ui_mode", "lumineer");
      window.localStorage.setItem("rm_theme", "light");
      window.__LM_DISABLE_WEBGL__ = true;
    });

    const t0 = Date.now();
    await page.goto("/dashboard", { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: "Research overview" })).toBeVisible();
    const dashboardTtiMs = Date.now() - t0;

    // Verify dashboard real counts match API
    const overview = await page.request.get(`/api/projects/${sampleId}/overview`, { headers: authHeaders }).then((r) => r.json());
    const wf = await page.request.get(`/api/projects/${sampleId}/workflow`, { headers: authHeaders }).then((r) => r.json());
    const completedCp = wf.checkpoints.filter((c: { status: string }) => c.status === "completed").length;
    await expect(page.getByText(`${completedCp}/${wf.checkpoints.length}`)).toBeVisible();
    await expect(page.getByText(String(overview.stats.fields_extracted)).first()).toBeVisible();

    // Dashboard computed-font checks: Newsreader H1, Plus Jakarta Sans card header, IBM Plex Mono metadata
    const dashTypo = await page.evaluate(() => {
      const h1Font = getComputedStyle(document.querySelector("h1")!).fontFamily;
      const cardH2 = Array.from(document.querySelectorAll("h2")).find((el) =>
        (el.textContent ?? "").includes("Today"),
      );
      const cardH2Font = cardH2 ? getComputedStyle(cardH2).fontFamily : "";
      const monoMeta = Array.from(document.querySelectorAll("div, span")).find((el) =>
        (el.textContent ?? "").trim() === "Analytical estimate, not proof",
      );
      const monoFont = monoMeta ? getComputedStyle(monoMeta).fontFamily : "";
      return { h1Font, cardH2Font, monoFont };
    });
    expect(dashTypo.h1Font).toMatch(/Newsreader/i);
    expect(dashTypo.cardH2Font).toMatch(/Plus Jakarta Sans/i);
    expect(dashTypo.monoFont).toMatch(/IBM Plex Mono/i);

    // Dashboard screenshots & axe-core in light and dark (1440x900 and 390x844)
    for (const theme of ["light", "dark"] as const) {
      await page.evaluate((th) => {
        window.localStorage.setItem("rm_theme", th);
        document.documentElement.classList.toggle("lm-dark", th === "dark");
        document.documentElement.classList.toggle("dark", th === "dark");
      }, theme);
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.waitForTimeout(300);
      await page.screenshot({ path: path.join(SHOT_DIR, `dashboard-1440x900-${theme}.png`), animations: "disabled" });
      const axe = await new AxeBuilder({ page }).analyze();
      const severe = axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
      expect(severe, `Dashboard axe violations (${theme}): ${JSON.stringify(severe.map((s) => ({ id: s.id, impact: s.impact, nodes: s.nodes.length })))}`).toEqual([]);

      await page.setViewportSize({ width: 390, height: 844 });
      await page.waitForTimeout(250);
      await page.screenshot({ path: path.join(SHOT_DIR, `dashboard-390x844-${theme}.png`), animations: "disabled" });
    }
    await page.setViewportSize({ width: 1440, height: 900 });

    // Visit all static routes + dynamic routes in Lumineer mode
    await page.evaluate(() => {
      window.localStorage.setItem("rm_theme", "light");
      document.documentElement.classList.remove("lm-dark", "dark");
    });
    for (const [, route] of ALL_STATIC_ROUTES) {
      await page.goto(route, { waitUntil: "domcontentloaded" });
      await expect(page.locator("#main")).toBeVisible();
    }
    const papers = await page.request.get(`/api/papers?project_id=${sampleId}`, { headers: authHeaders }).then((r) => r.json());
    if (papers.length > 0) {
      await page.goto(`/papers/${papers[0].id}`, { waitUntil: "domcontentloaded" });
      await expect(page.locator("#main")).toBeVisible();
    }
    await page.goto(`/projects/${sampleId}`, { waitUntil: "domcontentloaded" });
    await expect(page.locator("#main")).toBeVisible();

    // Full Lumineer workflow journey on the sample project (parity with legacy oracle)
    const wfBefore = await page.request.get(`/api/projects/${sampleId}/workflow`, { headers: authHeaders }).then((r) => r.json());
    if (wfBefore.state === "draft_brief") {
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
      await page.getByPlaceholder(/Why is this scope ready/i).fill("Lumineer E2E brief confirmation.");
      await page.getByRole("button", { name: /Confirm brief/i }).click();
      await page.waitForURL("**/topics");

      const genBtn = page.getByRole("button", { name: /Generate candidates/i }).first();
      await expect(genBtn).toBeVisible();
      await genBtn.click();
      const selectBtn = page.getByRole("button", { name: /Select this topic/i }).first();
      await expect(selectBtn).toBeVisible();
      await selectBtn.click();
      await page.getByPlaceholder(/Why are you choosing/i).fill("Lumineer E2E topic selection.");
      await page.getByRole("button", { name: /Record Checkpoint 2/i }).click();
      await page.waitForURL("**/survey");
    }

    const decisions = await page.request.get(`/api/projects/${sampleId}/decisions`, { headers: authHeaders }).then((r) => r.json());
    expect(decisions.length).toBeGreaterThanOrEqual(2);
    expect(decisions.some((d: { title: string }) => d.title.includes("Checkpoint 1"))).toBeTruthy();
    expect(decisions.some((d: { title: string }) => d.title.includes("Checkpoint 2"))).toBeTruthy();

    // Fault 1: aborted overview request renders clear offline fallback without crashing
    await page.route("**/api/projects/*/overview", (route) => route.abort("failed"));
    await page.goto("/dashboard", { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("alert").first()).toBeVisible();
    await page.unroute("**/api/projects/*/overview");

    // Soak: genuinely toggle legacy <-> lumineer 10 times; DB decisions unchanged
    const decisionsBefore = await page.request.get(`/api/projects/${sampleId}/decisions`, { headers: authHeaders }).then((r) => r.json());
    for (let i = 0; i < 10; i++) {
      const mode = i % 2 === 0 ? "legacy" : "lumineer";
      await page.evaluate((m) => { window.localStorage.setItem("rm_ui_mode", m); }, mode);
      await page.goto("/settings", { waitUntil: "domcontentloaded" });
      await expect(page.locator("#main")).toBeVisible();
      if (mode === "lumineer") {
        await expect(page.locator("html")).toHaveClass(/\blm\b/);
      } else {
        await expect(page.locator("html")).not.toHaveClass(/\blm\b/);
      }
    }
    const decisionsAfter = await page.request.get(`/api/projects/${sampleId}/decisions`, { headers: authHeaders }).then((r) => r.json());
    expect(decisionsAfter.length).toBe(decisionsBefore.length);

    // Fault 2: cleared localStorage recovers cleanly to unauthenticated LandingPage (no crash)
    await page.evaluate(() => {
      window.localStorage.clear();
      window.localStorage.setItem("rm_ui_mode", "lumineer");
    });
    await page.goto("/", { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

    expect(externalRequests).toEqual([]);
    expect(filterFatalConsole(consoleErrors)).toEqual([]);

    const prevPerf = fs.existsSync(PERF_FILE) ? JSON.parse(fs.readFileSync(PERF_FILE, "utf8")) : {};
    fs.writeFileSync(PERF_FILE, JSON.stringify({ ...prevPerf, dashboard_tti_ms: dashboardTtiMs }, null, 2));
  });
});
