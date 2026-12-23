import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { NAME } from "@/brand";

const ALLOWED_HEX = new Set([
  "#F5F2EA",
  "#FFFFFF",
  "#243B32",
  "#477A60",
  "#D6E2D6",
  "#7C8278",
  "#151F1A",
  "#202E26",
  "#78B88C",
]);

function walk(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) out.push(...walk(full));
    else if (/\.(css|ts|tsx|svg)$/.test(name) && !name.endsWith(".test.ts") && !name.endsWith(".test.tsx")) {
      out.push(full);
    }
  }
  return out;
}

function luminance(hex: string): number {
  const n = hex.replace("#", "");
  const rgb = [0, 2, 4].map((i) => {
    const v = parseInt(n.slice(i, i + 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
}

function contrast(a: string, b: string): number {
  const l1 = Math.max(luminance(a), luminance(b));
  const l2 = Math.min(luminance(a), luminance(b));
  return (l1 + 0.05) / (l2 + 0.05);
}

describe("Lumineer strict design system guards", () => {
  const root = resolve(process.cwd(), "src/lumineer");

  it("uses ONLY the 9 allowed palette hex values and no rgb()/hsl() literals", () => {
    const offenders: string[] = [];
    for (const file of walk(root)) {
      const content = readFileSync(file, "utf8");
      for (const m of content.matchAll(/#[0-9a-fA-F]{3,8}\b/g)) {
        const hex = m[0].toUpperCase();
        if (!ALLOWED_HEX.has(hex)) offenders.push(`${file}: ${hex}`);
      }
      if (/\b(?:rgba?|hsla?)\s*\(/i.test(content)) {
        offenders.push(`${file}: forbidden rgb()/hsl() literal`);
      }
    }
    expect(offenders).toEqual([]);
  });

  it("enforces minimum 12px font-size across Lumineer stylesheets", () => {
    const offenders: string[] = [];
    for (const file of walk(resolve(root, "theme")).filter((f) => f.endsWith(".css"))) {
      const content = readFileSync(file, "utf8");
      for (const m of content.matchAll(/font-size:\s*(\d+(?:\.\d+)?)px/g)) {
        if (Number(m[1]) < 12) offenders.push(`${file}: font-size ${m[1]}px`);
      }
    }
    expect(offenders).toEqual([]);
  });

  it("purges Bradley Hand and Kalam from Lumineer source and built assets", () => {
    const offenders: string[] = [];
    for (const file of walk(root)) {
      const content = readFileSync(file, "utf8");
      if (/bradley\s*hand|kalam/i.test(content)) {
        offenders.push(file);
      }
    }
    const assetsDir = resolve(process.cwd(), "dist/assets");
    if (existsSync(assetsDir)) {
      for (const f of readdirSync(assetsDir)) {
        if (/\.(js|css)$/.test(f)) {
          const text = readFileSync(join(assetsDir, f), "utf8");
          if (/bradley\s*hand|kalam/i.test(text)) offenders.push(`dist/assets/${f}`);
        }
      }
    }
    expect(offenders).toEqual([]);
  });

  it("meets WCAG AA contrast >= 4.5:1 for primary and darkened muted text pairings in both themes", () => {
    expect(contrast("#243B32", "#F5F2EA")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#243B32", "#FFFFFF")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#FFFFFF", "#477A60")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#243B32", "#D6E2D6")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#F5F2EA", "#151F1A")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#F5F2EA", "#202E26")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#151F1A", "#78B88C")).toBeGreaterThanOrEqual(4.5);
    // color-mix(in srgb, #243B32 72%, #7C8278) ~= #3C4F45
    expect(contrast("#3C4F45", "#F5F2EA")).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#3C4F45", "#FFFFFF")).toBeGreaterThanOrEqual(4.5);
    // UI component contrast (>= 3:1)
    expect(contrast("#7C8278", "#F5F2EA")).toBeGreaterThanOrEqual(3.0);
  });

  it("exports Lumineer brand and removes old name from HTML and built frontend", () => {
    expect(NAME).toBe("Lumineer");
    const html = readFileSync(resolve(process.cwd(), "index.html"), "utf8");
    expect(html).not.toMatch(/Research\s?Mind/i);

    const distHtml = resolve(process.cwd(), "dist/index.html");
    if (existsSync(distHtml)) {
      expect(readFileSync(distHtml, "utf8")).not.toMatch(/Research\s?Mind/i);
    }
    const assetsDir = resolve(process.cwd(), "dist/assets");
    if (existsSync(assetsDir)) {
      for (const f of readdirSync(assetsDir)) {
        if (f.endsWith(".js")) {
          const text = readFileSync(join(assetsDir, f), "utf8");
          expect(text, `Found old brand name in ${f}`).not.toMatch(/Research\s?Mind/i);
        }
      }
    }
  });
});
