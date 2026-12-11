import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DemoBadge, OutlookBadge, StatusBadge } from "@/components/ui/Badges";
import NewResearchPage from "@/app/research/new/page";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  usePathname: () => "/research/new",
}));

describe("UI Badges", () => {
  it("renders DEMO DATA badge clearly", () => {
    render(<DemoBadge />);
    expect(screen.getByText("DEMO DATA")).toBeInTheDocument();
  });

  it("renders status with text label, not color alone", () => {
    render(<StatusBadge status="completed" />);
    expect(screen.getByText("Completed")).toBeInTheDocument();
  });

  it("renders outlook label cleanly", () => {
    render(<OutlookBadge outlook="mixed" />);
    expect(screen.getByText("Mixed")).toBeInTheDocument();
  });
});

describe("NewResearchPage", () => {
  it("requires educational disclaimer acknowledgment before submit", () => {
    render(<NewResearchPage />);
    const submitBtn = screen.getByRole("button", {
      name: /Run Multi-Agent Research/i,
    });
    fireEvent.click(submitBtn);
    expect(
      screen.getByText(/Please acknowledge that this tool provides educational research/i)
    ).toBeInTheDocument();
  });
});
