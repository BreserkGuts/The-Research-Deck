"use client";

import React, { useEffect, useState } from "react";
import { researchApi } from "@/lib/api/client";
import type { MethodologyResponse } from "@/lib/schemas/api";

export default function MethodologyPage() {
  const [data, setData] = useState<MethodologyResponse | null>(null);

  useEffect(() => {
    researchApi
      .getMethodology()
      .then(setData)
      .catch(() => setData(null));
  }, []);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="font-serif-editorial text-3xl font-semibold text-[#E8E6E0]">
          Reliability Methodology &amp; Evidence Policy
        </h1>
        <p className="mt-1 text-sm text-[#A4ABB8]">
          How The Research Desk separates AI synthesis from deterministic
          evidence quality scoring.
        </p>
      </div>

      {!data ? (
        <div className="panel-surface rounded-xl p-6 text-sm text-[#A4ABB8]">
          Loading methodology specification...
        </div>
      ) : (
        <div className="space-y-6">
          <div className="panel-surface rounded-xl p-6 space-y-3">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#CDBB91]">
              Formula Version {data.formula_version}
            </div>
            <p className="text-sm leading-relaxed text-[#E8E6E0]">
              {data.interpretation}
            </p>
            <p className="text-xs leading-relaxed text-[#A4ABB8]">
              <strong>Conservative Missing-Data Policy:</strong>{" "}
              {data.conservative_policy}
            </p>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {data.dimensions.map((dim) => (
              <div
                key={dim.key}
                className="panel-surface rounded-xl border-l-4 border-l-[#83B49A] p-5"
              >
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-semibold text-[#E8E6E0]">
                    {dim.label}
                  </h2>
                  <span className="rounded-full bg-[#11151D] px-3 py-0.5 text-xs font-bold text-[#CDBB91]">
                    {Math.round(dim.weight * 100)}% weight
                  </span>
                </div>
                <p className="mt-2 text-sm leading-relaxed text-[#A4ABB8]">
                  {dim.description}
                </p>
              </div>
            ))}
          </div>

          <div className="panel-surface rounded-xl border-l-4 border-l-[#CDBB91] p-5 text-sm text-[#A4ABB8]">
            <strong className="text-[#E8E6E0]">Educational Boundary:</strong>{" "}
            {data.educational_boundary}
          </div>
        </div>
      )}
    </div>
  );
}
