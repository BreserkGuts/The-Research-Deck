"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  Compass,
  FilePlus2,
  History,
  LayoutDashboard,
  Settings,
} from "lucide-react";
import { researchApi } from "@/lib/api/client";
import type { ConfigStatusResponse } from "@/lib/schemas/api";
import { DemoBadge } from "@/components/ui/Badges";
import { cn } from "@/lib/utils/cn";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: Compass },
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/research/new", label: "New Research", icon: FilePlus2 },
  { href: "/history", label: "History", icon: History },
  { href: "/methodology", label: "Methodology", icon: BookOpen },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [config, setConfig] = useState<ConfigStatusResponse | null>(null);

  useEffect(() => {
    let active = true;
    researchApi
      .getConfigStatus()
      .then((res) => {
        if (active) setConfig(res);
      })
      .catch(() => {
        // Backend may still be booting; shell stays usable
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="relative min-h-screen bg-[#11151D] text-[#E8E6E0]">
      <img
        src="/assets/backgrounds/editorial-grid.svg"
        alt=""
        aria-hidden="true"
        className="no-print pointer-events-none fixed inset-0 h-full w-full object-cover opacity-55"
      />

      <div className="relative z-10 flex min-h-screen flex-col lg:flex-row">
        {/* Desktop left navigation */}
        <aside className="no-print hidden w-64 shrink-0 border-r border-[#CDBB91]/15 bg-[#11151D]/90 px-4 py-6 backdrop-blur lg:flex lg:flex-col lg:justify-between">
          <div>
            <Link
              href="/"
              className="mb-8 flex items-center gap-3 rounded-lg p-1.5 focus-visible:outline-2 focus-visible:outline-[#CDBB91]"
            >
              <img
                src="/assets/brand/app-icon.svg"
                alt="The Research Desk icon"
                className="h-9 w-9 shrink-0"
              />
              <div>
                <div className="text-sm font-bold tracking-wider text-[#E8E6E0]">
                  THE RESEARCH DESK
                </div>
                <div className="text-[11px] text-[#CDBB91]">
                  Multi-Agent Research
                </div>
              </div>
            </Link>

            <nav aria-label="Primary navigation" className="space-y-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-[#CDBB91]",
                      active
                        ? "border border-[#CDBB91]/30 bg-[#1B2230] text-[#E8E6E0]"
                        : "text-[#A4ABB8] hover:bg-[#1B2230]/60 hover:text-[#E8E6E0]"
                    )}
                  >
                    <Icon className="h-4 w-4 text-[#CDBB91]" aria-hidden="true" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="rounded-lg border border-[#CDBB91]/20 bg-[#1B2230]/80 p-3.5 text-xs text-[#A4ABB8]">
            <div className="mb-1 font-semibold text-[#E8E6E0]">
              Educational Boundary
            </div>
            <p className="leading-relaxed">
              Supports financial learning and evidence inspection. Not
              personalized investment advice.
            </p>
          </div>
        </aside>

        {/* Main area */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="no-print border-b border-[#CDBB91]/15 bg-[#11151D]/85 px-4 py-3 backdrop-blur sm:px-8">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3 lg:hidden">
                <Link href="/" className="flex items-center gap-2">
                  <img
                    src="/assets/brand/app-icon.svg"
                    alt="The Research Desk icon"
                    className="h-7 w-7"
                  />
                  <span className="text-sm font-bold tracking-wider">
                    THE RESEARCH DESK
                  </span>
                </Link>
              </div>

              <div className="hidden text-xs tracking-wide text-[#A4ABB8] lg:block">
                Independent research · Verifiable evidence · Transparent analysis
              </div>

              <div className="flex items-center gap-2.5">
                {config?.is_demo_mode !== false ? (
                  <DemoBadge />
                ) : (
                  <span className="inline-flex items-center rounded-full border border-[#83B49A]/40 bg-[#83B49A]/15 px-2.5 py-0.5 text-xs font-semibold text-[#83B49A]">
                    LIVE MODE
                  </span>
                )}
                <Link
                  href="/settings"
                  className="rounded-md border border-[#CDBB91]/25 bg-[#1B2230] px-2.5 py-1 text-xs text-[#E8E6E0] hover:border-[#CDBB91]/50"
                >
                  {config ? `${config.provider_mode.toUpperCase()} config` : "Config"}
                </Link>
              </div>
            </div>

            {/* Compact mobile navigation */}
            <nav
              aria-label="Mobile navigation"
              className="mt-3 flex gap-1.5 overflow-x-auto pb-1 lg:hidden"
            >
              {NAV_ITEMS.map((item) => {
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "shrink-0 rounded-md px-2.5 py-1.5 text-xs font-medium",
                      active
                        ? "bg-[#CDBB91] text-[#11151D]"
                        : "bg-[#1B2230] text-[#A4ABB8]"
                    )}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </header>

          <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-8 sm:py-8">
            {children}
          </main>

          <footer className="no-print border-t border-[#CDBB91]/10 px-4 py-4 text-center text-xs text-[#A4ABB8] sm:px-8">
            The Research Desk · Educational equity research workflow · No buy/sell
            recommendations or return guarantees.
          </footer>
        </div>
      </div>
    </div>
  );
}
