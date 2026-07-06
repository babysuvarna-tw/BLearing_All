"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Shield, Upload, AlertTriangle, CheckCircle } from "lucide-react";
import { api, AccountSummary, Report } from "@/lib/api";
import AccountCard from "@/components/AccountCard";

export default function HomePage() {
  const [accounts, setAccounts] = useState<AccountSummary[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.listAccounts(), api.listReports()])
      .then(([accts, rpts]) => {
        setAccounts(accts);
        setReports(rpts);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const totalVulns = accounts.reduce((s, a) => s + a.total_vulns, 0);
  const totalCritical = accounts.reduce((s, a) => s + (a.severity_counts.CRITICAL || 0), 0);
  const totalRepos = accounts.reduce((s, a) => s + a.repo_count, 0);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[80vh]">
        <div className="text-slate-400 animate-pulse text-lg">Loading dashboard…</div>
      </div>
    );
  }

  if (accounts.length === 0) {
    return <EmptyState />;
  }

  return (
    <div className="max-w-7xl mx-auto px-6 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-white">Security Dashboard</h1>
        <p className="text-slate-400 mt-1">
          AI-powered vulnerability remediation across all AWS accounts
        </p>
      </div>

      {/* Stats bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-8">
        <StatCard icon={<Shield className="w-5 h-5 text-blue-400" />} label="Accounts" value={accounts.length} color="blue" />
        <StatCard icon={<AlertTriangle className="w-5 h-5 text-red-400" />} label="Critical" value={totalCritical} color="red" />
        <StatCard icon={<AlertTriangle className="w-5 h-5 text-orange-400" />} label="Total Vulns" value={totalVulns} color="orange" />
        <StatCard icon={<CheckCircle className="w-5 h-5 text-green-400" />} label="Repos" value={totalRepos} color="green" />
      </div>

      {/* Last upload info */}
      {reports[0] && (
        <div className="mb-6 flex items-center justify-between bg-slate-800/40 border border-slate-700/40 rounded-xl px-5 py-3">
          <span className="text-sm text-slate-400">
            Last report: <span className="text-slate-200">{reports[0].original_filename}</span>
            {" · "}{reports[0].row_count} rows · {reports[0].mapped_count} mapped
          </span>
          <Link href="/upload" className="btn-primary text-sm py-1.5">
            Upload New Report
          </Link>
        </div>
      )}

      {/* Accounts grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-5">
        {accounts.map((acc) => (
          <AccountCard key={acc.id} account={acc} />
        ))}
      </div>
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  color,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  color: string;
}) {
  const bg: Record<string, string> = {
    blue: "bg-blue-900/20 border-blue-700/30",
    red: "bg-red-900/20 border-red-700/30",
    orange: "bg-orange-900/20 border-orange-700/30",
    green: "bg-green-900/20 border-green-700/30",
  };
  return (
    <div className={`card px-5 py-4 ${bg[color]}`}>
      <div className="flex items-center gap-2 mb-2">{icon}<span className="text-sm text-slate-400">{label}</span></div>
      <div className="text-3xl font-bold text-white">{value.toLocaleString()}</div>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center h-[80vh] text-center px-4">
      <Shield className="w-16 h-16 text-slate-600 mb-4" />
      <h2 className="text-2xl font-bold text-white mb-2">No vulnerability data yet</h2>
      <p className="text-slate-400 max-w-md mb-6">
        Upload a Wiz vulnerability report (CSV or XLS) to start the remediation pipeline.
      </p>
      <Link href="/upload" className="btn-primary flex items-center gap-2">
        <Upload className="w-4 h-4" />
        Upload Vulnerability Report
      </Link>
    </div>
  );
}
