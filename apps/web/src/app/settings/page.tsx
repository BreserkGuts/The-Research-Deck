"use client";

import React, { useEffect, useState } from "react";
import { Lock, ShieldCheck } from "lucide-react";
import { researchApi } from "@/lib/api/client";
import type { ConfigStatusResponse } from "@/lib/schemas/api";
import { DemoBadge } from "@/components/ui/Badges";

export default function SettingsPage() {
  const [config, setConfig] = useState<ConfigStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    researchApi
      .getConfigStatus()
      .then(setConfig)
      .catch((err) => setError(err?.message ?? "Failed to fetch configuration."));
  }, []);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="font-serif-editorial text-3xl font-semibold text-[#E8E6E0]">
          Environment &amp; Provider Configuration
        </h1>
        <p className="mt-1 text-sm text-[#A4ABB8]">
          Read-only status of server-side provider adapters. API secrets remain
          strictly on the FastAPI backend and are never sent to the browser.
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-400/40 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          {error}
        </div>
      )}

      {config && (
        <div className="space-y-4">
          <div className="panel-surface rounded-xl p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#E8E6E0]">
                <ShieldCheck className="h-4 w-4 text-[#83B49A]" aria-hidden="true" />
                Active Mode: {config.provider_mode.toUpperCase()}
              </div>
              {config.is_demo_mode && <DemoBadge />}
            </div>
            <p className="text-xs text-[#A4ABB8]">
              Environment: <code>{config.environment}</code> · LLM Provider:{" "}
              <code>{config.llm_provider}</code>
              {config.macro_prompt_version
                ? ` · Macro Prompt: v${config.macro_prompt_version}`
                : ""}
              {typeof config.macro_regime_inference_enabled === "boolean"
                ? ` · Macro Regime Inference: ${
                    config.macro_regime_inference_enabled ? "Enabled" : "Disabled"
                  }`
                : ""}
            </p>
            <div className="rounded-lg border border-amber-400/30 bg-amber-500/10 p-3 text-xs text-amber-100">
              <Lock className="mr-1.5 inline h-3.5 w-3.5" aria-hidden="true" />
              {config.single_user_local_warning}
            </div>
          </div>

          <div className="panel-surface rounded-xl p-5">
            <h2 className="mb-3 text-sm font-semibold text-[#E8E6E0]">
              Adapter Readiness Flags
            </h2>
            <div className="divide-y divide-[#CDBB91]/10">
              {Object.entries(config.providers).map(([name, info]) => (
                <div
                  key={name}
                  className="flex items-center justify-between py-2.5 text-sm"
                >
                  <span className="capitalize text-[#E8E6E0]">{name}</span>
                  <span
                    className={
                      info.configured ? "text-[#83B49A]" : "text-amber-300"
                    }
                  >
                    {info.configured
                      ? `Ready (${info.mode})`
                      : "Missing server-side key"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
