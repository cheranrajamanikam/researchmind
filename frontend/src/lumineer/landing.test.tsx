import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BrowserRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppProvider } from "@/context/AppContext";
import LandingPage from "./landing/LandingPage";

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ setup_required: false, user_name: "Tester" }), { status: 200 })),
  );
  window.__LM_DISABLE_WEBGL__ = true;
});

describe("Lumineer landing page", () => {
  it("renders honest sections, interactive sample citation, and WebGL-off fallback", async () => {
    const onBegin = vi.fn();
    const onSignIn = vi.fn();
    render(
      <BrowserRouter>
        <AppProvider>
          <LandingPage onBegin={onBegin} onSignIn={onSignIn} />
        </AppProvider>
      </BrowserRouter>,
    );

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/Illuminate\s*the\s*literature\./);
    expect(screen.getByText("Made for people who read for a living")).toBeInTheDocument();
    expect(screen.getByText("Private by default")).toBeInTheDocument();
    expect(screen.getByText("You stay in control")).toBeInTheDocument();
    expect(screen.getByText("Sample")).toBeInTheDocument();

    // No fabricated claims
    expect(document.body.textContent).not.toMatch(/trusted by|testimonials|awards|#1|10x/i);

    // Interactive citation resolves to verbatim sample quote
    await userEvent.click(screen.getByRole("button", { name: /inspect sample citation 1/i }));
    const detail = await screen.findByRole("region", { name: /sample citation detail/i });
    expect(within(detail).getByText(/Adaptive Retrieval obtains 41\.2 exact match/)).toBeInTheDocument();

    // All privacy toggles default off
    for (const sw of screen.getAllByRole("switch")) {
      expect(sw).toHaveAttribute("aria-checked", "false");
    }

    await userEvent.click(screen.getAllByRole("button", { name: "Begin a project" })[0]);
    expect(onBegin).toHaveBeenCalledTimes(1);
  });
});
