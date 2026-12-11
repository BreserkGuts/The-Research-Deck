import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FlaskConical,
  Loader2,
  XCircle,
} from "lucide-react";
import { cn } from "@/lib/utils/cn";

export function DemoBadge({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-[#CDBB91]/50 bg-[#CDBB91]/15 px-2.5 py-0.5 text-xs font-semibold tracking-wide text-[#CDBB91]",
        className
      )}
    >
      <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
      DEMO DATA
    </span>
  );
}

export function StatusBadge({
  status,
  className,
}: {
  status: string;
  className?: string;
}) {
  const normalized = status.toLowerCase();
  if (normalized === "completed") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full border border-[#83B49A]/40 bg-[#83B49A]/15 px-2.5 py-0.5 text-xs font-medium text-[#83B49A]",
          className
        )}
      >
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        Completed
      </span>
    );
  }
  if (normalized === "running") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full border border-[#7FA7D8]/40 bg-[#7FA7D8]/15 px-2.5 py-0.5 text-xs font-medium text-[#7FA7D8]",
          className
        )}
      >
        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
        Running
      </span>
    );
  }
  if (normalized === "failed") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full border border-rose-400/40 bg-rose-500/15 px-2.5 py-0.5 text-xs font-medium text-rose-300",
          className
        )}
      >
        <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
        Failed
      </span>
    );
  }
  if (normalized === "skipped") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full border border-amber-400/40 bg-amber-500/15 px-2.5 py-0.5 text-xs font-medium text-amber-200",
          className
        )}
      >
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        Skipped
      </span>
    );
  }
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-[#A99BCB]/40 bg-[#A99BCB]/15 px-2.5 py-0.5 text-xs font-medium text-[#A99BCB]",
        className
      )}
    >
      <Clock className="h-3.5 w-3.5" aria-hidden="true" />
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}

export function OutlookBadge({ outlook }: { outlook: string }) {
  const labels: Record<string, string> = {
    positive: "Positive",
    mixed: "Mixed",
    cautious: "Cautious",
    insufficient_evidence: "Insufficient evidence",
  };
  const tones: Record<string, string> = {
    positive: "border-emerald-700/30 bg-emerald-800/10 text-emerald-900",
    mixed: "border-[#7FA7D8]/50 bg-[#7FA7D8]/15 text-[#1B2230]",
    cautious: "border-amber-700/35 bg-amber-700/10 text-amber-950",
    insufficient_evidence: "border-rose-700/35 bg-rose-700/10 text-rose-950",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-3 py-1 text-sm font-semibold",
        tones[outlook] ?? "border-slate-500/40 bg-slate-500/10 text-slate-900"
      )}
    >
      {labels[outlook] ?? outlook}
    </span>
  );
}
