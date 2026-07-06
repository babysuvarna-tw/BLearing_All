import type { Metadata } from "next";
import "./globals.css";
import Navbar from "@/components/Navbar";

export const metadata: Metadata = {
  title: "Remidio – AI Vulnerability Remediation",
  description: "Automated vulnerability remediation pipeline powered by AI agents",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-950">
        <Navbar />
        <main className="pt-16">{children}</main>
      </body>
    </html>
  );
}
