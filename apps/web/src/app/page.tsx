"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Globe2,
  Newspaper,
  Scale,
  ShieldCheck,
} from "lucide-react";
import { researchApi } from "@/lib/api/client";
import type { RunSummaryResponse } from "@/lib/schemas/api";
import { DemoBadge, StatusBadge } from "@/components/ui/Badges";
import { formatUtcTimestamp } from "@/lib/utils/cn";

const SPECIALISTS = [
  {
    title: "01 · Market Intelligence",
    accent: "border-l-[#7FA7D8]",
    icon: BarChart3,
    description:
      "Examines financial statements, ratios, valuation multiples, and plain-language metric definitions without fabricating missing figures.",
  },
  {
    title: "02 · News & Sentiment",
    accent: "border-l-[#A99BCB]",
    icon: Newspaper,
    description:
      "Surfaces company and industry catalysts, applies documented sentiment rubrics, and deduplicates syndicated articles.",
  },
  {
    title: "03 · Macroeconomic Context",
    accent: "border-l-[#83B49A]",
    icon: Globe2,
    description:
      "Links US benchmark rates, inflation, and GDP growth to company sector sensitivity with explicit geography and time windows.",
  },
];

export default function HomePage() {
  const [recentRuns, setRecentRuns] = useState<RunSummaryResponse[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    researchApi
      .listRuns({ limit: 4 })
      .then((res) => setRecentRuns(res.items))
      .catch(() => setRecentRuns([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-8">
      {/* Editorial hero */}
      <section className="panel-surface rounded-2xl p-6 sm:p-10">
        <div className="mb-6">
          <img
            src="/assets/brand/research-desk-logo.svg"
            alt="The Research Desk — Independent, Verifiable, Transparent"
            className="h-14 w-auto sm:h-16"
          />
        </div>

        <div className="max-w-3xl space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#CDBB91]/30 bg-[#11151D] px-3 py-1 text-xs text-[#CDBB91]">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Educational Equity Research · US-Listed Equities (MVP)
          </div>
          <h1 className="font-serif-editorial text-3xl font-semibold tracking-tight text-[#E8E6E0] sm:text-5xl">
            Research beyond the headline.
          </h1>
          <p className="text-base leading-relaxed text-[#A4ABB8] sm:text-lg">
            Turn one equity question into a structured, source-linked research
            brief. Three independent specialist agents investigate market, news,
            and macroeconomic evidence in parallel before synthesis—and a separate
            deterministic engine scores evidence reliability.
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              href="/research/new"
              className="inline-flex items-center gap-2 rounded-lg bg-[#CDBB91] px-5 py-2.5 text-sm font-semibold text-[#11151D] transition hover:bg-[#d9c9a3] focus-visible:outline-2 focus-visible:outline-[#E8E6E0]"
            >
              Start research
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link
              href="/methodology"
              className="inline-flex items-center gap-2 rounded-lg border border-[#CDBB91]/30 bg-[#11151D] px-5 py-2.5 text-sm font-medium text-[#E8E6E0] hover:border-[#CDBB91]/60"
            >
              Inspect reliability formula
            </Link>
          </div>
        </div>
      </section>

      {/* Architecture overview */}
      <section aria-labelledby="agents-heading" className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2
              id="agents-heading"
              className="font-serif-editorial text-2xl font-semibold text-[#E8E6E0]"
            >
              Parallel specialists &amp; deterministic trust
            </h2>
            <p className="text-sm text-[#A4ABB8]">
              Synthesis happens only after evidence validation; reliability is
              scored deterministically, not by another LLM.
            </p>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {SPECIALISTS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className={`panel-surface rounded-xl border-l-4 p-5 ${item.accent}`}
              >
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-[#E8E6E0]">
                  <Icon className="h-4 w-4 text-[#CDBB91]" aria-hidden="true" />
                  {item.title}
                </div>
                <p className="text-sm leading-relaxed text-[#A4ABB8]">
                  {item.description}
                </p>
              </div>
            );
          })}
        </div>

        <div className="panel-surface flex flex-col gap-3 rounded-xl border-l-4 border-l-[#CDBB91] p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <Scale
              className="mt-0.5 h-5 w-5 shrink-0 text-[#CDBB91]"
              aria-hidden="true"
            />
            <div>
              <h3 className="text-sm font-semibold text-[#E8E6E0]">
                04 · Synthesis &amp; Deterministic Reliability Engine (v1.0)
              </h3>
              <p className="text-sm text-[#A4ABB8]">
                Separates research outlook from evidence quality (Source
                Credibility 30%, Freshness 20%, Evidence Completeness 20%,
                Cross-Source Agreement 15%, Data Completeness 15%).
              </p>
            </div>
          </div>
          <Link
            href="/dashboard"
            className="shrink-0 text-sm font-medium text-[#CDBB91] hover:underline"
          >
            Open Dashboard →
          </Link>
        </div>
      </section>

      {/* Recent research */}
      <section aria-labelledby="recent-heading" className="space-y-4">
        <div className="flex items-center justify-between">
          <h2
            id="recent-heading"
            className="font-serif-editorial text-2xl font-semibold text-[#E8E6E0]"
          >
            Recent research briefs
          </h2>
          <Link
            href="/history"
            className="text-sm font-medium text-[#CDBB91] hover:underline"
          >
            View full history →
          </Link>
        </div>

        {loading ? (
          <div className="panel-surface rounded-xl p-6 text-sm text-[#A4ABB8]">
            Loading recent research runs...
          </div>
        ) : recentRuns.length === 0 ? (
          <div className="panel-surface rounded-xl p-6 text-sm text-[#A4ABB8]">
            No runs saved yet. Launch your first{" "}
            <Link href="/research/new" className="text-[#CDBB91] underline">
              demo research brief
            </Link>
            .
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {recentRuns.map((run) => (
              <Link
                key={run.id}
                href={
                  run.status === "completed"
                    ? `/reports/${run.id}`
                    : `/research/${run.id}/progress`
                }
                className="panel-surface block rounded-xl p-5 transition hover:border-[#CDBB91]/45"
              >
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-lg font-bold text-[#E8E6E0]">
                      {run.ticker}
                    </span>
                    <span className="rounded bg-[#11151D] px-2 py-0.5 text-xs uppercase text-[#A4ABB8]">
                      {run.mode}
                    </span>
                    {run.is_demo && <DemoBadge />}
                  </div>
                  <StatusBadge status={run.status} />
                </div>
                <p className="mb-3 line-clamp-2 text-sm text-[#A4ABB8]">
                  {run.research_question}
                </p>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#A4ABB8]">
                  <span>{formatUtcTimestamp(run.created_at)}</span>
                  {run.overall_reliability !== null && (
                    <span className="font-medium text-[#83B49A]">
                      Reliability: {run.overall_reliability}/100 · Coverage:{" "}
                      {run.coverage_percent}%
                    </span>
                  )}
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
