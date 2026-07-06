# Remidio – AI-Driven Vulnerability Remediation Pipeline

> Automated vulnerability remediation with Human-in-the-Loop governance

## Architecture Overview

```
Upload Wiz Report (CSV/XLS)
         │
         ▼
   FastAPI Backend ──► SQLite DB
         │               │
         ▼               ▼
   Ingestion Service    Accounts / Repos / Vulns
   (repo_mapper.py)
         │
         ▼
   Next.js Dashboard
   ┌─────────────────────────────────┐
   │  Select Account → Select Repo  │
   │  → Review Vulnerabilities       │
   │  → Click "Run Remediation Agent"│
   └─────────────────────────────────┘
         │
         ▼
   LangGraph Agent (SSE stream)
   ├── Step 1: Load vulns from DB
   ├── Step 2: Fetch package.json (GitHub MCP – Phase 2)
   ├── Step 3: Calculate risk (HIGH/LOW) per package
   │     HIGH = major bump / minor on critical framework
   │     LOW  = patch / minor on utility / devDep
   ├── Step 4: Create PRs
   │     HIGH risk → 1 PR per issue
   │     LOW  risk → 1 bulk PR for the repo
   └── Step 5: Update Jira cards (Jira MCP – Phase 2)
```

## Quick Start (Local Development)

### Prerequisites
- Python 3.9+
- Node.js 18+

### Backend

```bash
cd APP_Remidio/backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# (edit .env if needed)

uvicorn main:app --reload --port 8000
```

API docs available at: http://localhost:8000/docs

### Frontend

```bash
cd APP_Remidio/frontend
npm install
npm run dev
```

Dashboard available at: http://localhost:3000

---

## User Flow

### 1. Upload a Report
Navigate to **Upload Report** in the navbar.  
Drop your Wiz AWS vulnerability export (`.csv`, `.xls`, or `.xlsx`).  
The backend will:
- Parse all rows
- Map `CloudProviderURL` → Lambda function → repository (via `repo_lambda_groups.py`)
- Group by AWS account
- Store everything in SQLite

### 2. Select Account
The dashboard shows all discovered **AWS accounts** as cards with severity breakdowns.  
Click an account to see all its repositories.

### 3. Select Repository
The account detail page shows a table of all repos with vulnerability counts.  
Click **View & Remediate** to open a specific repository.

### 4. Run the Remediation Agent
On the repository detail page you see the full vulnerability table.  
Click **Run Remediation Agent** to start the agentic pipeline.

The agent streams its progress live via **Server-Sent Events**:
- Loads pending vulnerabilities
- Fetches `package.json` (simulated; GitHub MCP in Phase 2)
- Calculates `High Breaking Risk` per package
- Creates individual PRs for HIGH risk packages
- Creates one bulk PR for LOW risk packages
- Updates Jira cards (simulated; Jira MCP in Phase 2)

---

## Project Structure

```
APP_Remidio/
├── backend/
│   ├── main.py               # FastAPI entry point
│   ├── config.py             # Settings (env vars)
│   ├── requirements.txt
│   ├── db/
│   │   ├── models.py         # SQLAlchemy ORM models
│   │   └── session.py        # Engine + get_db dependency
│   ├── api/routes/
│   │   ├── upload.py         # POST /api/upload
│   │   ├── accounts.py       # GET /api/accounts
│   │   ├── repos.py          # GET /api/repos/{id}
│   │   └── remediation.py    # POST/GET /api/remediation/*
│   ├── services/
│   │   ├── ingestion.py      # XLS/CSV parser + DB writer
│   │   ├── repo_mapper.py    # CloudProviderURL → repo
│   │   └── risk_calculator.py# Semver → HIGH/LOW risk
│   └── agents/
│       ├── state.py          # TypedDict agent state
│       └── graph.py          # Async remediation agent
└── frontend/
    ├── app/
    │   ├── page.tsx                              # Account dashboard
    │   ├── upload/page.tsx                       # File upload
    │   └── accounts/[id]/
    │       ├── page.tsx                          # Repo list
    │       └── repos/[repoId]/page.tsx           # Vuln table + agent
    ├── components/
    │   ├── AccountCard.tsx
    │   ├── VulnTable.tsx     # Sortable/filterable TanStack table
    │   ├── AgentLogPanel.tsx # SSE consumer – live agent log
    │   ├── SeverityBadge.tsx
    │   └── UploadZone.tsx
    └── lib/
        ├── api.ts            # Typed fetch wrappers
        └── utils.ts          # Color maps, helpers
```

---

## Phase 2 Roadmap

| Feature | What to do |
|---|---|
| **GitHub MCP** | Replace mock in `agents/graph.py` `step 2` with `MultiServerMCPClient` reading real `package.json` |
| **Jira MCP** | Replace mock in `step 5` with real Jira card transitions |
| **CircleCI self-healing** | Add webhook endpoint + healing agent node that reads build logs |
| **Playwright UI tests** | Trigger after successful Dev merge, gate Prod promotion |
| **LangGraph full graph** | Upgrade agent to proper `StateGraph` nodes when Python ≥3.10 |

---

## Wiz Report Column Mapping

The ingestion service auto-detects these column name variants:

| Canonical | Accepted variants |
|---|---|
| `cloud_provider_url` | `CloudProviderURL`, `Cloud Provider URL`, `Resource URL` |
| `account_name` | `Subscription name`, `Account Name`, `AWS Account Name` |
| `package_name` | `Package name`, `Library name` |
| `installed_version` | `Package version`, `Installed Version`, `Version` |
| `fix_versions` | `Fix versions`, `Fixed Version`, `Patched Versions` |
| `severity` | `Severity` |
| `cve_id` | `CVEs`, `CVE`, `CVE ID` |
