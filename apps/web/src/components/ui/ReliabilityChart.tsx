"use client";

import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ReliabilityDimensionDetail } from "@/lib/schemas/api";

const BAR_COLORS = ["#7FA7D8", "#83B49A", "#A99BCB", "#CDBB91", "#5E86B8"];

export function ReliabilityChart({
  dimensions,
}: {
  dimensions: Record<string, ReliabilityDimensionDetail>;
}) {
  const data = Object.entries(dimensions).map(([key, dim]) => ({
    key,
    name: dim.label,
    score: dim.score,
    weightPct: Math.round(dim.weight * 100),
  }));

  return (
    <div className="space-y-2">
      <div
        className="h-64 w-full"
        role="img"
        aria-label="Bar chart of reliability dimension scores from 0 to 100"
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 8, right: 24, left: 24, bottom: 8 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(27,34,48,0.12)" />
            <XAxis type="number" domain={[0, 100]} stroke="#1B2230" fontSize={12} />
            <YAxis
              type="category"
              dataKey="name"
              width={150}
              stroke="#1B2230"
              fontSize={12}
            />
            <Tooltip
              formatter={(value: number) => [`${value} / 100`, "Dimension Score"]}
            />
            <Bar dataKey="score" radius={[0, 4, 4, 0]}>
              {data.map((entry, idx) => (
                <Cell
                  key={entry.key}
                  fill={BAR_COLORS[idx % BAR_COLORS.length]}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-[#4B5565]">
        Text summary:{" "}
        {data.map((d) => `${d.name} ${d.score}/100 (${d.weightPct}%)`).join(" · ")}
      </p>
    </div>
  );
}
