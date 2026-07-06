const BASE = "";   // Next.js rewrites /api/* → FastAPI

// ── Types ────────────────────────────────────────────────────────────────

export interface Report {
  id: number;
  original_filename: string;
  row_count: number;
  mapped_count: number;
  status: string;
  uploaded_at: string;
}

export interface SeverityCounts {
  CRITICAL: number;
  HIGH: number;
  MEDIUM: number;
  LOW: number;
  UNKNOWN: number;
}

export interface AccountSummary {
  id: number;
  account_id: string;
  account_name: string;
  cloud_provider: string;
  repo_count: number;
  total_vulns: number;
  severity_counts: SeverityCounts;
}

export interface RepoSummary {
  id: number;
  name: string;
  github_url: string | null;
  total_vulns: number;
  pending_vulns: number;
  pr_created_vulns: number;
  severity_counts: SeverityCounts;
}

export interface AccountDetail {
  id: number;
  account_id: string;
  account_name: string;
  cloud_provider: string;
  repos: RepoSummary[];
}

export interface Vulnerability {
  id: number;
  title: string;
  cve_id: string | null;
  severity: string;
  status: string;
  cvss_score: number | null;
  entity_name: string;
  entity_type: string;
  lambda_function_name: string | null;
  package_name: string | null;
  installed_version: string | null;
  fix_versions: string | null;
  current_version: string | null;
  recommended_version: string | null;
  high_breaking_risk: boolean | null;
  risk_level: string | null;
  remediation_status: string;
  pr_url: string | null;
  jira_key: string | null;
  description: string | null;
  detected_at: string | null;
}

export interface RemediationRun {
  id: number;
  status: string;
  pr_count: number;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
}

export interface RepoDetail {
  id: number;
  name: string;
  github_url: string | null;
  account_id: number;
  vulnerabilities: Vulnerability[];
  recent_runs: RemediationRun[];
}

export interface AgentEvent {
  type: string;
  data: string;
  timestamp: string;
}

// ── API helpers ──────────────────────────────────────────────────────────

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${path} → ${res.status}: ${body}`);
  }
  return res.json();
}

export const api = {
  // Reports
  listReports: () => get<Report[]>("/api/reports"),

  // Accounts
  listAccounts: () => get<AccountSummary[]>("/api/accounts"),
  getAccount: (id: number) => get<AccountDetail>(`/api/accounts/${id}`),

  // Repos
  getRepo: (id: number) => get<RepoDetail>(`/api/repos/${id}`),
  getRepoVulns: (id: number) => get<Vulnerability[]>(`/api/repos/${id}/vulnerabilities`),

  // Remediation
  startRun: async (repoId: number): Promise<{ run_id: number; status: string }> => {
    const res = await fetch(`/api/remediation/run/${repoId}`, { method: "POST" });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  listRuns: (repoId: number) => get<RemediationRun[]>(`/api/remediation/runs/${repoId}`),

  // Upload
  uploadReport: async (file: File): Promise<Report> => {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch("/api/upload", { method: "POST", body: form });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
};
