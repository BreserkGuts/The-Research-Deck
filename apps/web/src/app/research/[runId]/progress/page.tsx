"use client";

import React, { use, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  StopCircle,
} from "lucide-react";
import { researchApi } from "@/lib/api/client";
import type { RunEventResponse, RunSummaryResponse } from "@/lib/schemas/api";
import { DemoBadge, StatusBadge } from "@/components/ui/Badges";
import { cn, formatUtcTimestamp } from "@/lib/utils/cn";

const PIPELINE_STEPS = [
  { key: "request", label: "01 · Request" },
  { key: "retrieve", label: "02 · Retrieve" },
  { key: "analyze", label: "03 · Analyze" },
  { key: "validate", label: "04 · Validate" },
  { key: "synthesize", label: "05 · Synthesize" },
  { key: "publish", label: "06 · Publish" },
];

const AGENT_LABELS: Record<string, { title: string; accent: string }> = {
  market: { title: "Market Intelligence", accent: "border-t-[#7FA7D8]" },
  news: { title: "News & Sentiment", accent: "border-t-[#A99BCB]" },
  macro: { title: "Macroeconomic Context", accent: "border-t-[#83B49A]" },
  synthesis: { title: "Research Synthesis", accent: "border-t-[#CDBB91]" },
};

function computeActiveStage(events: RunEventResponse[], runStatus?: string): number {
  if (runStatus === "completed") return 6;
  const types = new Set(events.map((e) => e.event_type));
  if (types.has("reliability.calculated") || types.has("run.completed")) return 5;
  if (types.has("synthesis.started")) return 4;
  if (types.has("evidence.validated")) return 3;
  if (types.has("agent.completed")) return 2;
  if (types.has("agent.started") || types.has("run.started")) return 1;
  return 0;
}

export default function RunProgressPage({
  params,
}: {
  params: Promise<{ runId: string }>;
}) {
  const { runId } = use(params);
  const [run, setRun] = useState<RunSummaryResponse | null>(null);
  const [events, setEvents] = useState<RunEventResponse[]>([]);
  const [connectionMode, setConnectionMode] = useState<"sse" | "polling" | "closed">("sse");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const lastSeqRef = useRef<number>(0);

  useEffect(() => {
    let cancelled = false;
    let eventSource: EventSource | null = null;
    let pollTimer: ReturnType<typeof setTimeout> | null = null;
    let pollDelayMs = 1000;

    const refreshRun = async () => {
      try {
        const latest = await researchApi.getRun(runId);
        if (!cancelled) setRun(latest);
        return latest;
      } catch (err) {
        if (!cancelled) {
          setErrorMsg(err instanceof Error ? err.message : "Failed to load run status.");
        }
        return null;
      }
    };

    const mergeEvent = (ev: RunEventResponse) => {
      lastSeqRef.current = Math.max(lastSeqRef.current, ev.seq);
      setEvents((prev) => {
        if (prev.some((p) => p.seq === ev.seq)) return prev;
        return [...prev, ev].sort((a, b) => a.seq - b.seq);
      });
    };

    const startPollingFallback = async () => {
      if (cancelled) return;
      setConnectionMode("polling");
      try {
        const [latestRun, missed] = await Promise.all([
          researchApi.getRun(runId),
          researchApi.getEvents(runId, lastSeqRef.current),
        ]);
        if (cancelled) return;
        setRun(latestRun);
        missed.forEach(mergeEvent);
        if (latestRun.status === "completed" || latestRun.status === "failed") {
          setConnectionMode("closed");
          return;
        }
      } catch {
        pollDelayMs = Math.min(8000, pollDelayMs * 1.5);
      }
      pollTimer = setTimeout(startPollingFallback, pollDelayMs);
    };

    const startSse = async () => {
      const initialRun = await refreshRun();
      const initialEvents = await researchApi.getEvents(runId, 0).catch(() => []);
      if (cancelled) return;
      initialEvents.forEach(mergeEvent);

      if (initialRun && (initialRun.status === "completed" || initialRun.status === "failed")) {
        setConnectionMode("closed");
        return;
      }

      if (typeof EventSource === "undefined") {
        startPollingFallback();
        return;
      }

      const streamUrl = researchApi.getStreamUrl(runId, lastSeqRef.current);
      eventSource = new EventSource(streamUrl);
      const eventTypes = [
        "run.queued",
        "run.started",
        "agent.started",
        "agent.progress",
        "agent.completed",
        "agent.failed",
        "evidence.validated",
        "synthesis.started",
        "reliability.calculated",
        "run.completed",
        "run.failed",
      ];

      const handleEvent = (raw: MessageEvent) => {
        try {
          const parsed = JSON.parse(raw.data) as RunEventResponse;
          mergeEvent(parsed);
          refreshRun();
          if (
            parsed.event_type === "run.completed" ||
            parsed.event_type === "run.failed"
          ) {
            eventSource?.close();
            setConnectionMode("closed");
          }
        } catch {
          // ignore malformed payload
        }
      };

      eventTypes.forEach((evt) => eventSource?.addEventListener(evt, handleEvent));
      eventSource.onerror = () => {
        eventSource?.close();
        if (!cancelled) {
          startPollingFallback();
        }
      };
    };

    startSse();

    return () => {
      cancelled = true;
      eventSource?.close();
      if (pollTimer) clearTimeout(pollTimer);
    };
  }, [runId]);

  const handleCancel = async () => {
    try {
      const updated = await researchApi.cancelRun(runId);
      setRun(updated);
    } catch {
      // ignore if already terminal
    }
  };

  const activeStage = computeActiveStage(events, run?.status);
  const failedSpecialists =
    run?.agents.filter((a) => a.agent_type !== "synthesis" && a.status === "failed") ??
    [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif-editorial text-3xl font-semibold text-[#E8E6E0]">
              {run ? `${run.ticker} Research Pipeline` : "Research Pipeline"}
            </h1>
            {run && <StatusBadge status={run.status} />}
            {run?.is_demo && <DemoBadge />}
          </div>
          <p className="mt-1 text-sm text-[#A4ABB8]">
            {run?.research_question ?? "Connecting to execution stream..."}
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <span className="rounded-md border border-[#CDBB91]/20 bg-[#1B2230] px-2.5 py-1 text-xs text-[#A4ABB8]">
            Stream: {connectionMode.toUpperCase()}
          </span>
          {run && (run.status === "queued" || run.status === "running") && (
            <button
              type="button"
              onClick={handleCancel}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-400/40 bg-rose-500/10 px-3 py-1.5 text-xs font-semibold text-rose-200 hover:bg-rose-500/20"
            >
              <StopCircle className="h-3.5 w-3.5" aria-hidden="true" />
              Cancel Run
            </button>
          )}
          {run?.status === "completed" && (
            <Link
              href={`/reports/${run.id}`}
              className="inline-flex items-center gap-2 rounded-lg bg-[#CDBB91] px-4 py-2 text-sm font-semibold text-[#11151D] hover:bg-[#d9c9a3]"
            >
              Open Research Memo
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          )}
        </div>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          {errorMsg}
        </div>
      )}

      {run?.status === "failed" && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          <div>
            <div className="font-semibold">
              Run Failed ({run.error_code ?? "ERROR"})
            </div>
            <p>{run.error_message}</p>
          </div>
        </div>
      )}

      {run?.status === "completed" && failedSpecialists.length > 0 && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-400/40 bg-amber-500/10 p-4 text-sm text-amber-100">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          <div>
            <div className="font-semibold">Partial Research Completed</div>
            <p>
              {failedSpecialists.map((f) => f.agent_type).join(", ")} branch(es)
              failed. Successful dimensions are preserved and reflected in reduced
              coverage ({run.coverage_percent}%).
            </p>
          </div>
        </div>
      )}

      {/* 6-step workflow bar */}
      <section aria-label="Workflow stages" className="panel-surface rounded-xl p-5">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {PIPELINE_STEPS.map((step, idx) => {
            const done = idx < activeStage || run?.status === "completed";
            const current = idx === activeStage && run?.status === "running";
            return (
              <div
                key={step.key}
                className={cn(
                  "rounded-lg border px-3 py-2.5 text-xs font-medium",
                  done
                    ? "border-[#83B49A]/40 bg-[#83B49A]/10 text-[#83B49A]"
                    : current
                    ? "border-[#7FA7D8]/50 bg-[#7FA7D8]/15 text-[#7FA7D8]"
                    : "border-[#CDBB91]/15 bg-[#11151D]/60 text-[#A4ABB8]"
                )}
              >
                <div className="flex items-center justify-between gap-1">
                  <span>{step.label}</span>
                  {done && <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Specialist cards */}
      <section aria-label="Agent statuses" className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {(run?.agents ?? []).map((agent) => {
          const meta = AGENT_LABELS[agent.agent_type] ?? {
            title: agent.agent_type,
            accent: "border-t-[#CDBB91]",
          };
          return (
            <div
              key={agent.agent_type}
              className={cn(
                "panel-surface rounded-xl border-t-4 p-4",
                meta.accent
              )}
            >
              <div className="mb-2 flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-[#E8E6E0]">
                  {meta.title}
                </h2>
                <StatusBadge status={agent.status} />
              </div>
              <p className="text-xs leading-relaxed text-[#A4ABB8]">
                {agent.summary ?? "Waiting for stage execution..."}
              </p>
              {agent.duration_ms !== null && (
                <div className="mt-2 text-[11px] text-[#A4ABB8]">
                  Duration: {agent.duration_ms} ms
                </div>
              )}
              {agent.agent_type === "macro" && agent.macro_analysis && (
                <div className="mt-2 rounded border border-[#83B49A]/25 bg-[#11151D]/60 px-2.5 py-1.5 text-[11px] text-[#A4ABB8]">
                  <div>
                    Observed:{" "}
                    <span className="text-[#E8E6E0]">
                      {
                        agent.macro_analysis.observed_indicators.filter(
                          (ind) => ind.value !== null && ind.status !== "missing"
                        ).length
                      }
                      /{agent.macro_analysis.observed_indicators.length}
                    </span>{" "}
                    ({agent.macro_analysis.data_status})
                  </div>
                  {agent.macro_analysis.inferred_regime && (
                    <div className="mt-0.5">
                      Inferred Regime:{" "}
                      <span className="text-[#CDBB91]">
                        {agent.macro_analysis.inferred_regime.label}
                      </span>{" "}
                      ({agent.macro_analysis.inferred_regime.claim_type})
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </section>

      {/* Live event timeline */}
      <section aria-label="Execution event timeline" className="panel-surface rounded-xl p-5">
        <h2 className="mb-3 text-base font-semibold text-[#E8E6E0]">
          Observable Event Timeline
        </h2>
        {events.length === 0 ? (
          <p className="text-sm text-[#A4ABB8]">Waiting for events...</p>
        ) : (
          <ol className="space-y-2.5">
            {events.map((ev) => (
              <li
                key={ev.seq}
                className="flex flex-wrap items-baseline justify-between gap-2 rounded-lg border border-[#CDBB91]/10 bg-[#11151D]/60 px-3.5 py-2 text-xs"
              >
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-[#CDBB91]">#{ev.seq}</span>
                  <span className="rounded bg-[#1B2230] px-1.5 py-0.5 font-mono text-[11px] text-[#7FA7D8]">
                    {ev.event_type}
                  </span>
                  <span className="text-[#E8E6E0]">{ev.message}</span>
                </div>
                <span className="text-[#A4ABB8]">
                  {formatUtcTimestamp(ev.created_at)}
                </span>
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}
