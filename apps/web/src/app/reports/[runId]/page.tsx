"use client";

import React, { use, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Download,
  ExternalLink,
  Printer,
  ShieldAlert,
} from "lucide-react";
import { researchApi } from "@/lib/api/client";
import type { ClaimItem, EvidenceItem, ReportResponse } from "@/lib/schemas/api";
import { DemoBadge, OutlookBadge, StatusBadge } from "@/components/ui/Badges";
import { ReliabilityChart } from "@/components/ui/ReliabilityChart";
import { cn, formatUtcTimestamp } from "@/lib/utils/cn";

type ReportTab =
  | "overview"
  | "market"
  | "news"
  | "macro"
  | "evidence"
  | "reliability"
  | "methodology";

const TABS: Array<{ id: ReportTab; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "market", label: "Market" },
  { id: "news", label: "News" },
  { id: "macro", label: "Macro" },
  { id: "evidence", label: "Evidence" },
  { id: "reliability", label: "Reliability" },
  { id: "methodology", label: "Methodology" },
];

export default function ReportPage({
  params,
}: {
  params: Promise<{ runId: string }>;
}) {
  const { runId } = use(params);
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [activeTab, setActiveTab] = useState<ReportTab>("overview");
  const [selectedClaim, setSelectedClaim] = useState<ClaimItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    researchApi
      .getReport(runId)
      .then((res) => setReport(res))
      .catch((err) =>
        setErrorMsg(
          err instanceof Error ? err.message : "Failed to load research report."
        )
      )
      .finally(() => setLoading(false));
  }, [runId]);

  const evidenceById = useMemo(() => {
    const map = new Map<string, EvidenceItem>();
    report?.evidence.forEach((ev) => map.set(ev.id, ev));
    return map;
  }, [report]);

  const claimsById = useMemo(() => {
    const map = new Map<string, ClaimItem>();
    report?.claims.forEach((c) => map.set(c.id, c));
    return map;
  }, [report]);

  if (loading) {
    return (
      <div className="panel-surface rounded-xl p-8 text-sm text-[#A4ABB8]">
        Loading structured research memo...
      </div>
    );
  }

  if (errorMsg || !report) {
    return (
      <div className="panel-surface space-y-4 rounded-xl p-8">
        <div className="text-base font-semibold text-rose-300">
          Report Unavailable
        </div>
        <p className="text-sm text-[#A4ABB8]">
          {errorMsg ?? "Report data could not be retrieved."}
        </p>
        <Link
          href={`/research/${runId}/progress`}
          className="inline-block text-sm font-medium text-[#CDBB91] underline"
        >
          View Run Progress →
        </Link>
      </div>
    );
  }

  const renderAgentSection = (agentKey: "market" | "news" | "macro") => {
    const agent = report.agents.find((a) => a.agent_type === agentKey);
    const findings = report.findings.filter((f) => f.agent_type === agentKey);
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1B2230]/15 pb-4">
          <div>
            <h2 className="font-serif-editorial text-2xl font-semibold text-[#11151D]">
              {agentKey === "market"
                ? "Market Intelligence"
                : agentKey === "news"
                ? "News & Sentiment"
                : "Macroeconomic Context"}
            </h2>
            <p className="mt-1 text-sm text-[#3F4856]">
              {agent?.summary ?? "No summary available."}
            </p>
          </div>
          {agent && <StatusBadge status={agent.status} className="bg-[#11151D]" />}
        </div>

        {/* Metrics with plain-language learner notes */}
        {agent && agent.metrics.length > 0 && (
          <div>
            <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#4B5565]">
              Structured Metrics &amp; Plain-Language Definitions
            </h3>
            <div className="grid gap-3 md:grid-cols-2">
              {agent.metrics.map((m) => (
                <div
                  key={m.name}
                  className="rounded-lg border border-[#1B2230]/15 bg-white/75 p-4"
                >
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-sm font-semibold text-[#11151D]">
                      {m.label}
                    </span>
                    <span className="text-lg font-bold text-[#1B2230]">
                      {m.value !== null
                        ? `${m.value} ${m.unit}`
                        : "Not available"}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-[#596272]">
                    Period: {m.period}
                    {m.as_of ? ` · As of ${formatUtcTimestamp(m.as_of)}` : ""}
                  </div>
                  {m.explanation && (
                    <p className="mt-2 text-xs leading-relaxed text-[#333C4A]">
                      {m.explanation}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Findings & inspectable claims */}
        <div className="space-y-3">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[#4B5565]">
            Evidence-Linked Findings
          </h3>
          {findings.length === 0 ? (
            <p className="text-sm text-[#4B5565]">
              Insufficient evidence or agent did not complete.
            </p>
          ) : (
            findings.map((finding) => {
              const linkedClaim = finding.claim_ids
                .map((id) => claimsById.get(id))
                .find(Boolean);
              return (
                <div
                  key={finding.id}
                  className="rounded-lg border border-[#1B2230]/15 bg-white/80 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="font-semibold text-[#11151D]">
                      {finding.heading}
                    </h4>
                    <span className="rounded bg-[#1B2230]/10 px-2 py-0.5 text-xs font-medium uppercase text-[#1B2230]">
                      {linkedClaim?.claim_type ?? "finding"} · {finding.importance}
                    </span>
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-[#2C3440]">
                    {finding.body}
                  </p>
                  {linkedClaim && (
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setSelectedClaim(linkedClaim)}
                        className="rounded-md border border-[#1B2230]/25 bg-[#F4F1E8] px-3 py-1 text-xs font-semibold text-[#11151D] hover:bg-[#e8e2d1]"
                      >
                        Inspect {linkedClaim.evidence_links.length} linked source(s)
                      </button>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* Limitations */}
        {agent && agent.limitations.length > 0 && (
          <div className="rounded-lg border border-amber-800/25 bg-amber-50 p-4 text-xs text-amber-950">
            <div className="mb-1 font-semibold">Agent Limitations</div>
            <ul className="list-disc space-y-1 pl-4">
              {agent.limitations.map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6">
      {/* Top action & header bar */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif-editorial text-3xl font-semibold text-[#E8E6E0]">
              {report.company.symbol} — {report.company.name}
            </h1>
            {report.is_demo && <DemoBadge />}
          </div>
          <p className="mt-1 text-xs text-[#A4ABB8]">
            {report.company.exchange} ({report.company.currency}) · Mode:{" "}
            {report.run.mode.toUpperCase()} · Generated:{" "}
            {formatUtcTimestamp(report.generated_at)}
          </p>
        </div>

        <div className="no-print flex flex-wrap items-center gap-2.5">
          <a
            href={researchApi.getExportMarkdownUrl(report.run.id)}
            download
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#CDBB91]/40 bg-[#1B2230] px-3.5 py-2 text-xs font-semibold text-[#E8E6E0] hover:border-[#CDBB91]"
          >
            <Download className="h-3.5 w-3.5 text-[#CDBB91]" aria-hidden="true" />
            Export Markdown
          </a>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#CDBB91] px-3.5 py-2 text-xs font-semibold text-[#11151D] hover:bg-[#d9c9a3]"
          >
            <Printer className="h-3.5 w-3.5" aria-hidden="true" />
            Print / PDF
          </button>
        </div>
      </div>

      {/* Paper memo container */}
      <article className="paper-surface rounded-2xl p-6 shadow-xl sm:p-8">
        {report.is_demo && (
          <div className="mb-5 rounded-lg border border-amber-800/30 bg-amber-100/80 px-4 py-2.5 text-xs font-medium text-amber-950">
            <strong>DEMO DATA:</strong> This memo uses deterministic offline
            educational fixtures and does not represent live market quotes.
          </div>
        )}

        {/* Question */}
        <div className="mb-6 border-b border-[#1B2230]/15 pb-4">
          <div className="text-xs font-bold uppercase tracking-wider text-[#596272]">
            Research Scope
          </div>
          <p className="mt-1 font-serif-editorial text-lg font-medium text-[#11151D]">
            {report.run.research_question}
          </p>
        </div>

        {/* Separated Outlook vs Data Reliability vs Research Coverage */}
        <div className="mb-6 grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-[#1B2230]/15 border-l-4 border-l-[#A99BCB] bg-white/80 p-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#596272]">
              Research Outlook
            </div>
            <div className="mt-2">
              <OutlookBadge outlook={report.outlook} />
            </div>
            <p className="mt-2 text-[11px] text-[#596272]">
              Synthesis classification — not a buy/sell recommendation.
            </p>
          </div>

          <div className="rounded-xl border border-[#1B2230]/15 border-l-4 border-l-[#83B49A] bg-white/80 p-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#596272]">
              Data Reliability
            </div>
            <div className="mt-1 text-2xl font-bold text-[#11151D]">
              {report.reliability.overall_score !== null
                ? `${report.reliability.overall_score} / 100`
                : "Insufficient"}
            </div>
            <p className="mt-1 text-[11px] text-[#596272]">
              Evidence quality only (Formula v
              {report.reliability.formula_version}).
            </p>
          </div>

          <div className="rounded-xl border border-[#1B2230]/15 border-l-4 border-l-[#CDBB91] bg-white/80 p-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#596272]">
              Research Coverage
            </div>
            <div className="mt-1 text-2xl font-bold text-[#11151D]">
              {report.coverage_percent}%
            </div>
            <p className="mt-1 text-[11px] text-[#596272]">
              Completed specialist branches across Market, News, and Macro.
            </p>
          </div>
        </div>

        {/* Navigation tabs */}
        <div
          role="tablist"
          aria-label="Report sections"
          className="no-print mb-6 flex flex-wrap gap-1.5 border-b border-[#1B2230]/15 pb-3"
        >
          {TABS.map((tab) => (
            <button
              key={tab.id}
              role="tab"
              aria-selected={activeTab === tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "rounded-lg px-3.5 py-1.5 text-xs font-semibold transition",
                activeTab === tab.id
                  ? "bg-[#11151D] text-[#E8E6E0]"
                  : "bg-white/70 text-[#2C3440] hover:bg-white"
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Tab content */}
        {activeTab === "overview" && (
          <div className="space-y-6">
            <section>
              <h2 className="font-serif-editorial text-2xl font-semibold text-[#11151D]">
                Executive Summary
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-[#2C3440]">
                {report.executive_summary}
              </p>
            </section>

            {/* Bull / Base / Bear scenarios */}
            <section>
              <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#4B5565]">
                Scenario Considerations (Educational Scenarios, Not Predictions)
              </h3>
              <div className="grid gap-4 md:grid-cols-3">
                {[
                  { title: "Bull Considerations", items: report.bull_case, border: "border-t-emerald-700" },
                  { title: "Base Considerations", items: report.base_case, border: "border-t-[#7FA7D8]" },
                  { title: "Bear Considerations", items: report.bear_case, border: "border-t-rose-700" },
                ].map((col) => (
                  <div
                    key={col.title}
                    className={cn(
                      "rounded-xl border border-[#1B2230]/15 border-t-4 bg-white/80 p-4",
                      col.border
                    )}
                  >
                    <h4 className="mb-2 text-sm font-semibold text-[#11151D]">
                      {col.title}
                    </h4>
                    {col.items.length === 0 ? (
                      <p className="text-xs text-[#596272]">Not available.</p>
                    ) : (
                      <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-[#2C3440]">
                        {col.items.map((pt, i) => (
                          <li key={i}>{pt}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            </section>

            {/* Disagreements and limitations */}
            <section className="grid gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-[#1B2230]/15 bg-white/80 p-4">
                <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-[#11151D]">
                  <ShieldAlert className="h-4 w-4 text-amber-700" aria-hidden="true" />
                  Cross-Source Disagreements
                </h3>
                {report.disagreements.length === 0 ? (
                  <p className="text-xs text-[#596272]">
                    No explicit contradictions flagged across specialists.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {report.disagreements.map((d, i) => (
                      <div key={i} className="text-xs text-[#2C3440]">
                        <div className="font-semibold text-[#11151D]">
                          {d.topic}
                        </div>
                        <p className="mt-0.5">{d.summary}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-xl border border-amber-800/25 bg-amber-50 p-4">
                <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-amber-950">
                  <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                  Key Risks &amp; Limitations
                </h3>
                <ul className="list-disc space-y-1 pl-4 text-xs text-amber-950">
                  {report.limitations.map((lim, i) => (
                    <li key={i}>{lim}</li>
                  ))}
                </ul>
              </div>
            </section>
          </div>
        )}

        {activeTab === "market" && renderAgentSection("market")}
        {activeTab === "news" && renderAgentSection("news")}
        {activeTab === "macro" && renderAgentSection("macro")}

        {activeTab === "evidence" && (
          <div className="space-y-4">
            <h2 className="font-serif-editorial text-2xl font-semibold text-[#11151D]">
              Validated Evidence Ledger ({report.evidence.length})
            </h2>
            <div className="overflow-x-auto rounded-xl border border-[#1B2230]/15 bg-white/85">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#1B2230]/15 bg-[#1B2230]/5 uppercase text-[#4B5565]">
                  <tr>
                    <th className="px-4 py-3">Source</th>
                    <th className="px-4 py-3">Publisher &amp; Type</th>
                    <th className="px-4 py-3">Tier</th>
                    <th className="px-4 py-3">Published</th>
                    <th className="px-4 py-3">Retrieved</th>
                    <th className="px-4 py-3">Flags</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1B2230]/10">
                  {report.evidence.map((ev) => (
                    <tr key={ev.id}>
                      <td className="px-4 py-3">
                        <div className="font-semibold text-[#11151D]">
                          {ev.title}
                        </div>
                        <a
                          href={ev.url}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-0.5 inline-flex items-center gap-1 text-[#295186] hover:underline"
                        >
                          {ev.url}
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      </td>
                      <td className="px-4 py-3 text-[#2C3440]">
                        <div>{ev.publisher}</div>
                        <div className="text-[11px] text-[#596272]">
                          {ev.source_type}
                        </div>
                      </td>
                      <td className="px-4 py-3 uppercase text-[#11151D]">
                        {ev.credibility_tier}
                      </td>
                      <td className="px-4 py-3 text-[#2C3440]">
                        {formatUtcTimestamp(ev.published_at)}
                      </td>
                      <td className="px-4 py-3 text-[#2C3440]">
                        {formatUtcTimestamp(ev.retrieved_at)}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1">
                          {ev.is_demo && (
                            <span className="rounded bg-amber-200/70 px-1.5 py-0.5 text-[10px] font-semibold text-amber-950">
                              DEMO
                            </span>
                          )}
                          {ev.is_stale && (
                            <span className="rounded bg-rose-200/70 px-1.5 py-0.5 text-[10px] font-semibold text-rose-950">
                              STALE
                            </span>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === "reliability" && (
          <div className="space-y-6">
            <div>
              <h2 className="font-serif-editorial text-2xl font-semibold text-[#11151D]">
                Deterministic Reliability Breakdown (v
                {report.reliability.formula_version})
              </h2>
              <p className="mt-1 text-xs text-[#4B5565]">
                {report.reliability.disclaimer}
              </p>
            </div>

            <div className="rounded-xl border border-[#1B2230]/15 bg-white/85 p-4">
              <ReliabilityChart dimensions={report.reliability.dimensions} />
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              {Object.entries(report.reliability.dimensions).map(([key, dim]) => (
                <div
                  key={key}
                  className="rounded-xl border border-[#1B2230]/15 bg-white/85 p-4"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-[#11151D]">
                      {dim.label} ({Math.round(dim.weight * 100)}%)
                    </span>
                    <span className="text-lg font-bold text-[#1B2230]">
                      {dim.score} / 100
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#333C4A]">
                    {dim.explanation}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeTab === "methodology" && (
          <div className="space-y-4 text-sm text-[#2C3440]">
            <h2 className="font-serif-editorial text-2xl font-semibold text-[#11151D]">
              Methodology &amp; Educational Boundary
            </h2>
            <p>{report.educational_disclaimer}</p>
            <p>
              Market, News, and Macro agents investigate independently in parallel.
              Evidence validation checks URLs, timestamps, source metadata, and
              deduplicates syndicated origins before synthesis. Reliability is
              calculated deterministically in Python (formula v
              {report.reliability.formula_version}).
            </p>
          </div>
        )}
      </article>

      {/* Claim-to-Evidence Inspector Modal/Drawer */}
      {selectedClaim && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Claim evidence provenance"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
        >
          <div className="paper-surface max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl p-6 shadow-2xl">
            <div className="mb-3 flex items-start justify-between gap-4">
              <div>
                <div className="text-xs font-bold uppercase tracking-wider text-[#596272]">
                  Claim Provenance ({selectedClaim.claim_type})
                </div>
                <p className="mt-1 text-sm font-semibold text-[#11151D]">
                  {selectedClaim.text}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedClaim(null)}
                className="rounded-lg bg-[#11151D] px-3 py-1 text-xs font-semibold text-[#E8E6E0]"
              >
                Close
              </button>
            </div>

            <div className="space-y-3">
              {selectedClaim.evidence_links.map((link) => {
                const ev = evidenceById.get(link.evidence_id);
                if (!ev) return null;
                return (
                  <div
                    key={`${selectedClaim.id}-${ev.id}`}
                    className="rounded-lg border border-[#1B2230]/15 bg-white p-3.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-[#11151D]">
                        {ev.title}
                      </span>
                      <span
                        className={cn(
                          "rounded px-2 py-0.5 text-[10px] font-bold uppercase",
                          link.relationship === "contradicts"
                            ? "bg-rose-100 text-rose-900"
                            : "bg-emerald-100 text-emerald-900"
                        )}
                      >
                        {link.relationship}
                      </span>
                    </div>
                    <div className="mt-1 text-[#4B5565]">
                      {ev.publisher} · {ev.source_type} · Published:{" "}
                      {formatUtcTimestamp(ev.published_at)}
                    </div>
                    {ev.snippet && (
                      <p className="mt-2 text-[#2C3440]">{ev.snippet}</p>
                    )}
                    <a
                      href={ev.url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-2 inline-flex items-center gap-1 text-[#295186] hover:underline"
                    >
                      Open source reference
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </a>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
