"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Search } from "lucide-react";
import { researchApi } from "@/lib/api/client";
import type { RunSummaryResponse } from "@/lib/schemas/api";
import { DemoBadge, StatusBadge } from "@/components/ui/Badges";
import { formatUtcTimestamp } from "@/lib/utils/cn";

export default function HistoryPage() {
  const [runs, setRuns] = useState<RunSummaryResponse[]>([]);
  const [total, setTotal] = useState(0);
  const [tickerFilter, setTickerFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const loadRuns = useCallback(async () => {
    setLoading(true);
    try {
      const res = await researchApi.listRuns({
        ticker: tickerFilter.trim() || undefined,
        status: statusFilter || undefined,
        limit: 25,
      });
      setRuns(res.items);
      setTotal(res.total);
    } catch {
      setRuns([]);
    } finally {
      setLoading(false);
    }
  }, [tickerFilter, statusFilter]);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif-editorial text-3xl font-semibold text-[#E8E6E0]">
            Research History
          </h1>
          <p className="text-sm text-[#A4ABB8]">
            Revisit persisted reports, compare run timestamps, and verify
            methodology versions ({total} total).
          </p>
        </div>
        <Link
          href="/research/new"
          className="rounded-lg bg-[#CDBB91] px-4 py-2 text-sm font-semibold text-[#11151D] hover:bg-[#d9c9a3]"
        >
          New Research
        </Link>
      </div>

      {/* Filters */}
      <div className="panel-surface flex flex-wrap items-center gap-3 rounded-xl p-4">
        <div className="relative flex-1 min-w-[180px]">
          <Search
            className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#A4ABB8]"
            aria-hidden="true"
          />
          <input
            type="text"
            aria-label="Filter by ticker"
            value={tickerFilter}
            onChange={(e) => setTickerFilter(e.target.value.toUpperCase())}
            placeholder="Filter ticker (e.g. DEMO, AAPL)..."
            className="w-full rounded-lg border border-[#CDBB91]/20 bg-[#11151D] py-2 pl-9 pr-3 text-sm text-[#E8E6E0] placeholder:text-[#A4ABB8]/60"
          />
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-[#CDBB91]/20 bg-[#11151D] px-3 py-2 text-sm text-[#E8E6E0]"
        >
          <option value="">All statuses</option>
          <option value="completed">Completed</option>
          <option value="running">Running</option>
          <option value="queued">Queued</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      {loading ? (
        <div className="panel-surface rounded-xl p-6 text-sm text-[#A4ABB8]">
          Loading saved runs...
        </div>
      ) : runs.length === 0 ? (
        <div className="panel-surface rounded-xl p-6 text-sm text-[#A4ABB8]">
          No saved runs match your filters.
        </div>
      ) : (
        <div className="space-y-3">
          {runs.map((run) => (
            <div
              key={run.id}
              className="panel-surface flex flex-col justify-between gap-4 rounded-xl p-5 sm:flex-row sm:items-center"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-lg font-bold text-[#E8E6E0]">
                    {run.ticker}
                  </span>
                  <span className="text-sm text-[#A4ABB8]">
                    {run.company_name ?? ""}
                  </span>
                  <StatusBadge status={run.status} />
                  {run.is_demo && <DemoBadge />}
                </div>
                <p className="text-sm text-[#A4ABB8]">{run.research_question}</p>
                <div className="text-xs text-[#A4ABB8]">
                  Created: {formatUtcTimestamp(run.created_at)} · Mode:{" "}
                  {run.mode.toUpperCase()} · Coverage: {run.coverage_percent}%
                  {run.overall_reliability !== null &&
                    ` · Reliability: ${run.overall_reliability}/100`}
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-3">
                <Link
                  href={`/research/${run.id}/progress`}
                  className="rounded-lg border border-[#CDBB91]/25 bg-[#11151D] px-3.5 py-2 text-xs font-medium text-[#E8E6E0]"
                >
                  Pipeline
                </Link>
                {run.status === "completed" && (
                  <Link
                    href={`/reports/${run.id}`}
                    className="rounded-lg bg-[#CDBB91] px-3.5 py-2 text-xs font-semibold text-[#11151D]"
                  >
                    Open Memo
                  </Link>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
