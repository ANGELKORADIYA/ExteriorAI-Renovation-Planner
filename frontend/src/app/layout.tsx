import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ExteriorAI Planner — Exterior House Renovation & Cost Estimation",
  description:
    "Upload a house photo, map structural regions, preview exterior materials realistically, and estimate material quantities and renovation costs.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
