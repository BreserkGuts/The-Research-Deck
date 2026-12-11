import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/layout/AppShell";

export const metadata: Metadata = {
  title: "The Research Desk — Multi-Agent Investment Research Assistant",
  description:
    "Independent research, verifiable evidence, and transparent analysis for financial learners.",
  icons: {
    icon: "/assets/brand/app-icon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased selection:bg-[#CDBB91]/30 selection:text-[#E8E6E0]">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
