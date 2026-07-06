"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ChevronRight, Play, GitPullRequest } from "lucide-react";
import { api, RepoDetail } from "@/lib/api";
import VulnTable from "@/components/VulnTable";
import AgentLogPanel from "@/components/AgentLogPanel";

export default function RepoPage() {
  const { accountId, repoId } = useParams<{ accountId: string; repoId: string }>();
  const [repo, setRepo] = useState<RepoDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [runId, setRunId] = useState<number | null>(null);
  const [starting, setStarting] = useState(false);
  const [agentDone, setAgentDone] = useState(false);

  const loadRepo = useCallback(() => {
    api.getRepo(Number(repoId))
      .then(setRepo)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [repoId]);

  useEffect(() => { loadRepo(); }, [loadRepo]);

  async function handleStartRemediation() {
    setStarting(true);
    try {
      const { run_id } = await api.startRun(Number(repoId));
      setRunId(run_id);
      setAgentDone(false);
    } catch (err) {
      alert(`Failed to start remediation: ${err}`);
    } finally {
      setStarting(false);
    }
  }

  function handleAgentComplete() {
    setAgentDone(true);
    // Reload repo data to reflect updated statuses
    setTimeout(loadRepo, 500);
  }

  if (loading) return <LoadingState />;
  if (!repo) return <div className="p-8 text-red-400">Repository not found.</div>;

  const pendingCount = repo.vulnerabilities.filter(v => v.remediation_status === "PENDING").length;
  const prCount = repo.vulnerabilities.filter(v => v.remediation_status === "PR_CREATED").length;
  const hasActiveRun = runId !== null && !agentDone;

  return (
    <div className="max-w-7xl mx-auto px-6 py-8">
      {/* Breadcrumb */}
      <nav className="flex items-center gap-2 text-sm text-slate-400 mb-6">
        <Link href="/" className="hover:text-white transition-colors">Dashboard</Link>
        <ChevronRight className="w-4 h-4" />
        <Link href={`/accounts/${accountId}`} className="hover:text-white transition-colors">
          Account
        </Link>
        <ChevronRight className="w-4 h-4" />
        <span className="text-white">{repo.name}</span>
      </nav>

      {/* Header + action */}
      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white">{repo.name}</h1>
          {repo.github_url && (
            <a
              href={repo.github_url}
              target="_blank"
              rel="noreferrer"
              className="text-blue-400 hover:text-blue-300 text-sm mt-1 inline-block"
            >
              {repo.github_url}
            </a>
          )}
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right text-sm">
            <div className="text-slate-400">
              <span className="text-white font-semibold">{pendingCount}</span> pending ·{" "}
              <span className="text-purple-400 font-semibold">{prCount}</span> PRs created
            </div>
          </div>
          <button
            className="btn-primary flex items-center gap-2 disabled:opacity-40"
            onClick={handleStartRemediation}
            disabled={starting || hasActiveRun || pendingCount === 0}
          >
            {hasActiveRun ? (
              <>
                <span className="w-2 h-2 bg-green-400 rounded-full animate-pulse" />
                Agent Running…
              </>
            ) : (
              <>
                <Play className="w-4 h-4" />
                Run Remediation Agent
              </>
            )}
          </button>
        </div>
      </div>

      {/* Agent log panel */}
      {runId !== null && (
        <div className="mb-6">
          <AgentLogPanel
            runId={runId}
            onComplete={handleAgentComplete}
          />
        </div>
      )}

      {/* PR summary after completion */}
      {agentDone && prCount > 0 && (
        <div className="mb-6 card p-4 border-purple-700/40 bg-purple-900/10 flex items-center gap-3">
          <GitPullRequest className="w-5 h-5 text-purple-400" />
          <span className="text-purple-300">
            {prCount} Pull Request(s) created. Check the table below for PR links.
          </span>
        </div>
      )}

      {/* Vulnerability table */}
      <VulnTable vulnerabilities={repo.vulnerabilities} />

      {/* Recent runs */}
      {repo.recent_runs.length > 0 && (
        <div className="mt-8">
          <h3 className="text-slate-400 text-sm font-medium mb-3">Recent Remediation Runs</h3>
          <div className="space-y-2">
            {repo.recent_runs.map((run) => (
              <div key={run.id} className="flex items-center justify-between card px-4 py-3 text-sm">
                <div className="flex items-center gap-3">
                  <RunStatusDot status={run.status} />
                  <span className="text-slate-300">Run #{run.id}</span>
                  <span className="text-slate-500">{run.status}</span>
                </div>
                <div className="text-slate-500">
                  {run.pr_count} PR(s) · {run.started_at ? new Date(run.started_at).toLocaleString() : "—"}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function RunStatusDot({ status }: { status: string }) {
  const colors: Record<string, string> = {
    COMPLETED: "bg-green-500",
    RUNNING: "bg-blue-500 animate-pulse",
    FAILED: "bg-red-500",
    PENDING: "bg-slate-500",
  };
  return <span className={`w-2 h-2 rounded-full ${colors[status] ?? "bg-slate-500"}`} />;
}

function LoadingState() {
  return (
    <div className="max-w-7xl mx-auto px-6 py-8 animate-pulse space-y-4">
      <div className="h-8 bg-slate-700/50 rounded w-64" />
      <div className="card h-96" />
    </div>
  );
}
