"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { FilePlus2, Info } from "lucide-react";
import { researchApi } from "@/lib/api/client";
import type { RunSummaryResponse } from "@/lib/schemas/api";
import { DemoBadge, StatusBadge } from "@/components/ui/Badges";
import { formatUtcTimestamp } from "@/lib/utils/cn";

export default function DashboardPage() {
  const [runs, setRuns] = useState<RunSummaryResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    researchApi
      .listRuns({ limit: 10 })
      .then((res) => setRuns(res.items))
      .catch((err) => setError(err?.message ?? "Unable to reach research API."))
      .finally(() => setLoading(false));
  }, []);

  const completed = runs.filter((r) => r.status === "completed");
  const avgReliability =
    completed.length > 0
      ? Math.round(
          completed.reduce((acc, r) => acc + (r.overall_reliability ?? 0), 0) /
            completed.length
        )
      : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif-editorial text-3xl font-semibold text-[#E8E6E0]">
            Research Dashboard
          </h1>
          <p className="text-sm text-[#A4ABB8]">
            Monitor recent equity investigations and launch new multi-agent runs.
          </p>
        </div>
        <Link
          href="/research/new"
          className="inline-flex items-center gap-2 rounded-lg bg-[#CDBB91] px-4 py-2.5 text-sm font-semibold text-[#11151D] hover:bg-[#d9c9a3]"
        >
          <FilePlus2 className="h-4 w-4" aria-hidden="true" />
          Start research
        </Link>
      </div>

      {/* Disclosure */}
      <div className="panel-surface flex items-start gap-3 rounded-xl border-l-4 border-l-[#CDBB91] p-4 text-sm text-[#A4ABB8]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#CDBB91]" aria-hidden="true" />
        <p>
          <strong className="text-[#E8E6E0]">Educational Use Notice:</strong>{" "}
          The Research Desk helps learners organize evidence across Market,
          News, and Macro dimensions. It does not provide personalized financial
          advice or guaranteed forecasts.
        </p>
      </div>

      {/* Stats */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="panel-surface rounded-xl p-5">
          <div className="text-xs uppercase tracking-wider text-[#A4ABB8]">
            Saved Runs
          </div>
          <div className="mt-1 text-2xl font-bold text-[#E8E6E0]">
            {runs.length}
          </div>
        </div>
        <div className="panel-surface rounded-xl p-5">
          <div className="text-xs uppercase tracking-wider text-[#A4ABB8]">
            Completed Memos
          </div>
          <div className="mt-1 text-2xl font-bold text-[#83B49A]">
            {completed.length}
          </div>
        </div>
        <div className="panel-surface rounded-xl p-5">
          <div className="text-xs uppercase tracking-wider text-[#A4ABB8]">
            Avg. Evidence Reliability
          </div>
          <div className="mt-1 text-2xl font-bold text-[#CDBB91]">
            {avgReliability !== null ? `${avgReliability} / 100` : "—"}
          </div>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          {error}
        </div>
      )}

      {/* Recent table */}
      <section className="panel-surface overflow-hidden rounded-xl">
        <div className="border-b border-[#CDBB91]/15 px-5 py-4">
          <h2 className="text-base font-semibold text-[#E8E6E0]">
            Recent Research Runs
          </h2>
        </div>

        {loading ? (
          <div className="p-6 text-sm text-[#A4ABB8]">Loading runs...</div>
        ) : runs.length === 0 ? (
          <div className="p-6 text-sm text-[#A4ABB8]">
            No research runs yet. Click <strong>Start research</strong> to begin.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#CDBB91]/10 bg-[#11151D]/50 text-xs uppercase tracking-wider text-[#A4ABB8]">
                <tr>
                  <th className="px-5 py-3">Ticker</th>
                  <th className="px-5 py-3">Company</th>
                  <th className="px-5 py-3">Mode</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Reliability</th>
                  <th className="px-5 py-3">Created</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#CDBB91]/10">
                {runs.map((run) => (
                  <tr key={run.id} className="hover:bg-[#11151D]/30">
                    <td className="px-5 py-3.5 font-semibold text-[#E8E6E0]">
                      <div className="flex items-center gap-2">
                        {run.ticker}
                        {run.is_demo && <DemoBadge />}
                      </div>
                    </td>
                    <td className="px-5 py-3.5 text-[#A4ABB8]">
                      {run.company_name ?? "Resolving..."}
                    </td>
                    <td className="px-5 py-3.5 uppercase text-[#A4ABB8]">
                      {run.mode}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge status={run.status} />
                    </td>
                    <td className="px-5 py-3.5 text-[#E8E6E0]">
                      {run.overall_reliability !== null
                        ? `${run.overall_reliability}/100`
                        : "—"}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-[#A4ABB8]">
                      {formatUtcTimestamp(run.created_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <Link
                        href={
                          run.status === "completed"
                            ? `/reports/${run.id}`
                            : `/research/${run.id}/progress`
                        }
                        className="font-medium text-[#CDBB91] hover:underline"
                      >
                        {run.status === "completed" ? "Open Memo" : "View Progress"}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
