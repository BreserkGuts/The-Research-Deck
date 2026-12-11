"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowRight, Sparkles, Zap } from "lucide-react";
import { ApiError, researchApi } from "@/lib/api/client";
import type { ResearchMode } from "@/lib/schemas/api";
import { cn } from "@/lib/utils/cn";

const SAMPLE_PROMPTS = [
  {
    ticker: "DEMO",
    question:
      "What are the primary revenue drivers, margin pressures, and macro risks for DEMO Holdings over the next 12 months?",
  },
  {
    ticker: "AAPL",
    question:
      "How do services profitability, hardware cycle demand, and interest rates shape AAPL's 12-month risk profile?",
  },
  {
    ticker: "MSFT",
    question:
      "What evidence supports cloud growth durability versus capital expenditure pressure for MSFT?",
  },
];

export default function NewResearchPage() {
  const router = useRouter();
  const [ticker, setTicker] = useState("DEMO");
  const [question, setQuestion] = useState(SAMPLE_PROMPTS[0].question);
  const [mode, setMode] = useState<ResearchMode>("quick");
  const [acknowledged, setAcknowledged] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);

    const cleanTicker = ticker.trim().toUpperCase();
    if (!/^[A-Z0-9.-]{1,12}$/.test(cleanTicker)) {
      setErrorMsg(
        "Ticker must be 1–12 uppercase letters/numbers (optional '.' or '-')."
      );
      return;
    }
    if (question.trim().length < 10) {
      setErrorMsg("Research question must be at least 10 characters.");
      return;
    }
    if (!acknowledged) {
      setErrorMsg(
        "Please acknowledge that this tool provides educational research, not financial advice."
      );
      return;
    }

    setSubmitting(true);
    try {
      const created = await researchApi.createRun({
        ticker: cleanTicker,
        research_question: question.trim(),
        mode,
      });
      router.push(`/research/${created.id}/progress`);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(`${err.code}: ${err.message}`);
      } else {
        setErrorMsg("Unable to submit research run. Ensure the FastAPI server is running.");
      }
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="font-serif-editorial text-3xl font-semibold text-[#E8E6E0]">
          Start New Research
        </h1>
        <p className="mt-1 text-sm text-[#A4ABB8]">
          Enter one US-listed equity ticker and define your research scope.
          Market, News, and Macro agents will investigate in parallel.
        </p>
      </div>

      {/* Quick-fill samples */}
      <div className="panel-surface rounded-xl p-4">
        <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#CDBB91]">
          Demo Presets
        </div>
        <div className="flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((sample) => (
            <button
              key={sample.ticker}
              type="button"
              onClick={() => {
                setTicker(sample.ticker);
                setQuestion(sample.question);
              }}
              className="rounded-lg border border-[#CDBB91]/25 bg-[#11151D] px-3 py-1.5 text-xs font-medium text-[#E8E6E0] hover:border-[#CDBB91]/60"
            >
              Use {sample.ticker} fixture
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="panel-surface space-y-6 rounded-2xl p-6">
        {errorMsg && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-lg border border-rose-400/40 bg-rose-500/10 p-3.5 text-sm text-rose-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMsg}</span>
          </div>
        )}

        <div>
          <label
            htmlFor="ticker-input"
            className="mb-1.5 block text-sm font-medium text-[#E8E6E0]"
          >
            US Equity Ticker
          </label>
          <input
            id="ticker-input"
            type="text"
            value={ticker}
            maxLength={12}
            onChange={(e) => setTicker(e.target.value.toUpperCase())}
            placeholder="e.g. DEMO, AAPL, MSFT"
            className="w-full rounded-lg border border-[#CDBB91]/25 bg-[#11151D] px-4 py-2.5 text-base font-semibold tracking-wider text-[#E8E6E0] placeholder:text-[#A4ABB8]/50 focus:border-[#CDBB91] focus:outline-none"
            required
          />
          <p className="mt-1 text-xs text-[#A4ABB8]">
            MVP scope supports one US-listed equity per run (1–12 characters).
          </p>
        </div>

        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <label
              htmlFor="question-input"
              className="text-sm font-medium text-[#E8E6E0]"
            >
              Research Question &amp; Scope
            </label>
            <span className="text-xs text-[#A4ABB8]">
              {question.trim().length} / 1000
            </span>
          </div>
          <textarea
            id="question-input"
            rows={4}
            maxLength={1000}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Describe what risks, growth drivers, or financial metrics you want examined..."
            className="w-full rounded-lg border border-[#CDBB91]/25 bg-[#11151D] px-4 py-2.5 text-sm text-[#E8E6E0] placeholder:text-[#A4ABB8]/50 focus:border-[#CDBB91] focus:outline-none"
            required
          />
        </div>

        <fieldset>
          <legend className="mb-2 text-sm font-medium text-[#E8E6E0]">
            Research Mode
          </legend>
          <div className="grid gap-3 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => setMode("quick")}
              className={cn(
                "rounded-xl border p-4 text-left transition",
                mode === "quick"
                  ? "border-[#CDBB91] bg-[#11151D]"
                  : "border-[#CDBB91]/20 bg-[#11151D]/40 hover:border-[#CDBB91]/40"
              )}
            >
              <div className="mb-1 flex items-center gap-2 text-sm font-semibold text-[#E8E6E0]">
                <Zap className="h-4 w-4 text-[#7FA7D8]" aria-hidden="true" />
                Quick Research
              </div>
              <p className="text-xs text-[#A4ABB8]">
                Concise overview across Market, News, and Macro dimensions for
                rapid orientation.
              </p>
            </button>

            <button
              type="button"
              onClick={() => setMode("deep")}
              className={cn(
                "rounded-xl border p-4 text-left transition",
                mode === "deep"
                  ? "border-[#CDBB91] bg-[#11151D]"
                  : "border-[#CDBB91]/20 bg-[#11151D]/40 hover:border-[#CDBB91]/40"
              )}
            >
              <div className="mb-1 flex items-center gap-2 text-sm font-semibold text-[#E8E6E0]">
                <Sparkles className="h-4 w-4 text-[#A99BCB]" aria-hidden="true" />
                Deep Research
              </div>
              <p className="text-xs text-[#A4ABB8]">
                Expanded liquidity/cash-flow inspection, deeper evidence
                synthesis, and broader caveats.
              </p>
            </button>
          </div>
        </fieldset>

        <label className="flex items-start gap-3 rounded-lg border border-[#CDBB91]/20 bg-[#11151D]/60 p-3.5 text-sm text-[#E8E6E0]">
          <input
            type="checkbox"
            checked={acknowledged}
            onChange={(e) => setAcknowledged(e.target.checked)}
            className="mt-1 h-4 w-4 accent-[#CDBB91]"
          />
          <span>
            I understand this is educational research, not financial advice.
          </span>
        </label>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-lg bg-[#CDBB91] px-5 py-2.5 text-sm font-semibold text-[#11151D] hover:bg-[#d9c9a3] disabled:opacity-50"
          >
            {submitting ? "Launching pipeline..." : "Run Multi-Agent Research"}
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </form>
    </div>
  );
}
