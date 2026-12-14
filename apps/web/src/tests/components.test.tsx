import React, { Suspense, act } from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DemoBadge, OutlookBadge, StatusBadge } from "@/components/ui/Badges";
import NewResearchPage from "@/app/research/new/page";
import ReportPage from "@/app/reports/[runId]/page";
import { researchApi } from "@/lib/api/client";
import type { ReportResponse } from "@/lib/schemas/api";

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

function buildMockReport(overrides?: Partial<ReportResponse>): ReportResponse {
  const macroAnalysis = {
    prompt_version: "2.0",
    data_status: "complete" as const,
    observed_indicators: [
      {
        name: "us_policy_rate",
        label: "US Policy Rate",
        value: 4.25,
        unit: "percent",
        geography: "United States",
        period: "Q4 2026 (DEMO)",
        as_of: "2026-11-30T12:00:00Z",
        status: "observed" as const,
        source_ref: "macro-rates-series",
        publisher: "DEMO Central Bank",
        is_demo: true,
      },
      {
        name: "us_core_cpi_yoy",
        label: "US Core CPI (YoY)",
        value: null,
        unit: "percent",
        geography: "United States",
        period: "Nov 2026 (DEMO)",
        as_of: null,
        status: "missing" as const,
        source_ref: "macro-cpi-gdp",
        publisher: "DEMO Statistics Bureau",
        is_demo: true,
      },
    ],
    inferred_regime: {
      classification: "mixed_uncertain" as const,
      label: "Mixed / Transitional Macro Backdrop",
      stance: "mixed" as const,
      claim_type: "hypothesis" as const,
      confidence_label: "low" as const,
      summary: "Partial macro coverage (1/2 indicators observed): regime remains tentative.",
      rationale: "Only US Policy Rate at 4.25% was observed; US Core CPI is missing.",
      supporting_indicators: ["us_policy_rate"],
      missing_indicators: ["us_core_cpi_yoy"],
      caveats: ["Missing indicator(s) were not interpolated or fabricated: us_core_cpi_yoy."],
      inference_source: "deterministic_rules" as const,
      prompt_version: "2.0",
    },
    separation_enforced: true,
    warnings: ["Observed macro indicator 'US Core CPI (YoY)' (us_core_cpi_yoy) is unavailable; preserved as null."],
  };

  return {
    run: {
      id: "run-123",
      ticker: "DEMO",
      company_name: "DEMO Holdings Inc.",
      exchange: "NASDAQ",
      currency: "USD",
      research_question: "Test macro separation rendering",
      mode: "quick",
      status: "completed",
      coverage_percent: 100,
      is_demo: true,
      overall_reliability: 85,
      outlook: "mixed",
      created_at: "2026-12-10T12:00:00Z",
      started_at: "2026-12-10T12:00:01Z",
      completed_at: "2026-12-10T12:00:03Z",
      error_code: null,
      error_message: null,
      agents: [],
    },
    company: {
      symbol: "DEMO",
      name: "DEMO Holdings Inc.",
      exchange: "NASDAQ",
      currency: "USD",
      sector: "Software",
      is_demo: true,
    },
    is_demo: true,
    outlook: "mixed",
    executive_summary: "DEMO executive summary",
    coverage_percent: 100,
    agents: [
      {
        agent_type: "macro",
        status: "completed",
        started_at: "2026-12-10T12:00:01Z",
        completed_at: "2026-12-10T12:00:02Z",
        duration_ms: 120,
        summary: "Macro summary",
        limitations: [],
        metrics: [],
        macro_analysis: macroAnalysis,
        error_code: null,
      },
    ],
    findings: [],
    claims: [],
    evidence: [],
    bull_case: [],
    base_case: [],
    bear_case: [],
    key_risks: [],
    disagreements: [],
    limitations: [],
    reliability: {
      overall_score: 85,
      formula_version: "1.0",
      calculated_at: "2026-12-10T12:00:03Z",
      dimensions: {},
      inputs: {},
      disclaimer: "Evidence reliability is not investment confidence or a prediction.",
    },
    macro_analysis: macroAnalysis,
    generated_at: "2026-12-10T12:00:03Z",
    educational_disclaimer: "Educational research only.",
    ...overrides,
  };
}

describe("ReportPage Macro Separation UI", () => {
  it("renders observed indicators separately from inferred regime and keeps missing values as Not available", async () => {
    const mockReport = buildMockReport();
    vi.spyOn(researchApi, "getReport").mockResolvedValueOnce(mockReport);

    await act(async () => {
      render(
        <Suspense fallback={<div>Loading...</div>}>
          <ReportPage params={Promise.resolve({ runId: "run-123" })} />
        </Suspense>
      );
    });

    const macroTab = await screen.findByRole("tab", { name: "Macro" });
    fireEvent.click(macroTab);

    await waitFor(() => {
      expect(
        screen.getByText(/Observed Data vs\. Inferred Market Regime Separation/i)
      ).toBeInTheDocument();
    });
    expect(screen.getByText("Observed Macroeconomic Indicators")).toBeInTheDocument();
    expect(screen.getByText("Inferred Market Regime (Not Observed Fact)")).toBeInTheDocument();
    expect(screen.getByText("4.25 percent")).toBeInTheDocument();
    expect(screen.getAllByText("Not available").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/hypothesis · low confidence/i)).toBeInTheDocument();
  });

  it("renders non-misleading unavailable alert when macro agent failed", async () => {
    const failedMacroReport = buildMockReport({
      coverage_percent: 67,
      macro_analysis: null,
      agents: [
        {
          agent_type: "macro",
          status: "failed",
          started_at: "2026-12-10T12:00:01Z",
          completed_at: "2026-12-10T12:00:02Z",
          duration_ms: 90,
          summary: "Macroeconomic Context data unavailable due to provider/execution error.",
          limitations: ["Macroeconomic Context unavailable"],
          metrics: [],
          macro_analysis: null,
          error_code: "MACRO_AGENT_ERROR",
        },
      ],
    });
    vi.spyOn(researchApi, "getReport").mockResolvedValueOnce(failedMacroReport);

    await act(async () => {
      render(
        <Suspense fallback={<div>Loading...</div>}>
          <ReportPage params={Promise.resolve({ runId: "run-123" })} />
        </Suspense>
      );
    });

    const macroTab = await screen.findByRole("tab", { name: "Macro" });
    fireEvent.click(macroTab);

    await waitFor(() => {
      expect(
        screen.getByText(/Macroeconomic Context Unavailable \(MACRO_AGENT_ERROR\)/i)
      ).toBeInTheDocument();
    });
    expect(
      screen.getByText(/no market regime was inferred or fabricated/i)
    ).toBeInTheDocument();
  });
});
