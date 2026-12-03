import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import DashboardLayout from "@/components/layout/DashboardLayout";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "QuantLab — Quantitative Trading Research Platform",
  description:
    "Institutional-grade quantitative research, strategy backtesting, Monte Carlo simulation, and prop firm risk analysis platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`dark ${inter.variable}`}>
      <body className="bg-[#0f1117] text-[#e4e4e7] min-h-screen antialiased selection:bg-blue-500/30 selection:text-white">
        <DashboardLayout>{children}</DashboardLayout>
      </body>
    </html>
  );
}
