"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ChevronRight, Server } from "lucide-react";
import { api, AccountDetail } from "@/lib/api";
import SeverityBadge from "@/components/SeverityBadge";
import { SEVERITY_COLORS, SEVERITY_DOT } from "@/lib/utils";

export default function AccountPage() {
  const { accountId } = useParams<{ accountId: string }>();
  const [account, setAccount] = useState<AccountDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");

  useEffect(() => {
    api.getAccount(Number(accountId))
      .then(setAccount)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [accountId]);

  if (loading) return <LoadingState />;
  if (!account) return <div className="p-8 text-red-400">Account not found.</div>;

  const filtered = account.repos.filter((r) =>
    r.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="max-w-7xl mx-auto px-6 py-8">
      {/* Breadcrumb */}
      <nav className="flex items-center gap-2 text-sm text-slate-400 mb-6">
        <Link href="/" className="hover:text-white transition-colors">Dashboard</Link>
        <ChevronRight className="w-4 h-4" />
        <span className="text-white">{account.account_name}</span>
      </nav>

      {/* Header */}
      <div className="flex items-start justify-between mb-8">
        <div>
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-blue-600/20 border border-blue-600/30 flex items-center justify-center">
              <Server className="w-5 h-5 text-blue-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white">{account.account_name}</h1>
              <p className="text-slate-400 text-sm">{account.account_id} · {account.cloud_provider}</p>
            </div>
          </div>
        </div>
        <div className="text-right">
          <div className="text-3xl font-bold text-white">{account.repos.length}</div>
          <div className="text-slate-400 text-sm">repositories</div>
        </div>
      </div>

      {/* Search */}
      <div className="mb-5">
        <input
          type="text"
          placeholder="Search repositories…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full max-w-sm bg-slate-800/60 border border-slate-700/50 rounded-lg px-4 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-blue-500/50"
        />
      </div>

      {/* Repo table */}
      <div className="card overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-700/50">
              <th className="text-left px-4 py-3 text-slate-400 font-medium">Repository</th>
              <th className="text-center px-3 py-3 text-red-400 font-medium">Critical</th>
              <th className="text-center px-3 py-3 text-orange-400 font-medium">High</th>
              <th className="text-center px-3 py-3 text-yellow-400 font-medium">Medium</th>
              <th className="text-center px-3 py-3 text-blue-400 font-medium">Low</th>
              <th className="text-center px-3 py-3 text-slate-400 font-medium">Total</th>
              <th className="text-center px-3 py-3 text-slate-400 font-medium">PRs Created</th>
              <th className="text-right px-4 py-3"></th>
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 && (
              <tr>
                <td colSpan={8} className="text-center text-slate-500 py-10">
                  No repositories match your search.
                </td>
              </tr>
            )}
            {filtered.map((repo) => (
              <tr
                key={repo.id}
                className="border-b border-slate-700/30 hover:bg-slate-700/20 transition-colors"
              >
                <td className="px-4 py-3">
                  <div className="font-medium text-white">{repo.name}</div>
                  {repo.github_url && (
                    <div className="text-slate-500 text-xs truncate max-w-xs">{repo.github_url}</div>
                  )}
                </td>
                <td className="text-center px-3 py-3">
                  <SevCount count={repo.severity_counts.CRITICAL} color="text-red-400" />
                </td>
                <td className="text-center px-3 py-3">
                  <SevCount count={repo.severity_counts.HIGH} color="text-orange-400" />
                </td>
                <td className="text-center px-3 py-3">
                  <SevCount count={repo.severity_counts.MEDIUM} color="text-yellow-400" />
                </td>
                <td className="text-center px-3 py-3">
                  <SevCount count={repo.severity_counts.LOW} color="text-blue-400" />
                </td>
                <td className="text-center px-3 py-3 text-white font-semibold">
                  {repo.total_vulns}
                </td>
                <td className="text-center px-3 py-3">
                  {repo.pr_created_vulns > 0 ? (
                    <span className="text-purple-400 font-medium">{repo.pr_created_vulns}</span>
                  ) : (
                    <span className="text-slate-600">—</span>
                  )}
                </td>
                <td className="text-right px-4 py-3">
                  <Link
                    href={`/accounts/${accountId}/repos/${repo.id}`}
                    className="btn-primary text-xs py-1.5 px-3"
                  >
                    View & Remediate
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function SevCount({ count, color }: { count: number; color: string }) {
  if (!count) return <span className="text-slate-700">—</span>;
  return <span className={`font-semibold ${color}`}>{count}</span>;
}

function LoadingState() {
  return (
    <div className="max-w-7xl mx-auto px-6 py-8">
      <div className="animate-pulse space-y-4">
        <div className="h-8 bg-slate-700/50 rounded w-48" />
        <div className="h-4 bg-slate-700/30 rounded w-32" />
        <div className="card h-64" />
      </div>
    </div>
  );
}
