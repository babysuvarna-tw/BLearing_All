# RemidioV1 – Base Version (AVR POC)

This is the **base version** pipeline for AI-driven remediation based on `WizIssues.csv`.
It follows the AVR POC flow and produces two XLS files:

- `low_risk.xlsx`
- `high_risk.xlsx`

It also generates **placeholder Jira cards** in `output/jira_cards/` (one per high‑risk CVE and one bulk card per repo for low‑risk).

## What this version does

1) **Repo mapping (Lambda)** using `repo_lambda_groups.py` and `CloudProviderURL`  
2) **Deduplicate by CVE** (only one row per CVE)  
3) **Present version** from repo lockfiles (for Lambda) or Wiz `Version` (for VM/Container)  
4) **LLM recommended version** (always, cached by CVE)  
5) **Risk level** from LLM assessment of breaking-change likelihood  
6) **Split into low/high risk XLS files**  

## Requirements

Install deps:

```bash
cd RemidioV1
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Configuration

Copy the template and fill values:

```bash
cp .env.example .env
```

Required:

- `ANTHROPIC_API_KEY`
- `GITHUB_MCP_URL` (remote MCP URL)
- `GIT_MCP_TOKEN` (PAT for MCP if required)
- `GITHUB_OWNER` (org/user for repo lookup)

## Run

From project root **RemidioV1**, all commands and default paths live inside `remidio_v1`:

```bash
# Main pipeline (defaults: remidio_v1/data/WizIssues.csv → remidio_v1/output)
python -m remidio_v1 pipeline

# Override paths
python -m remidio_v1 pipeline --input remidio_v1/data/WizIssues.csv --output-dir remidio_v1/output
```

## Google Sheets input

Set the following env vars or pass the CLI flags:

- `GOOGLE_SHEET_URL` (full URL or sheet ID)
- `GOOGLE_SHEET_TAB` (optional input worksheet name)
- `GOOGLE_SHEET_OUTPUT_TAB` (output worksheet name, default `Remidio_Clean`)
- `GOOGLE_SERVICE_ACCOUNT_FILE` (path to service account JSON)

Example (sheet-only clean export):

```bash
python -m remidio_v1 pipeline --sheet-url "<sheet-url>" --output-sheet-tab "Remidio_Clean" --sheet-only
```

## Output (default: remidio_v1/output/)

```
remidio_v1/output/
  remidio_clean.xlsx
  remidio_clean_dedup.xlsx
  repo_update_plan.xlsx
  low_risk.xlsx
  high_risk.xlsx
  jira_cards/
    high/
    low/
```

## Notes

- If MCP access fails, Lambda rows fall back to Wiz `Version`.
- CVE dedupe is **CVE-only** (per your requirement).
- GitHub MCP tool used: `get_file_contents` (read‑only).

## Prep-only (no LLM calls)

Generate clean/dedup/update-plan files and stop before LLM:

```bash
python -m remidio_v1 pipeline --input remidio_v1/data/WizIssues.csv --output-dir remidio_v1/output --prep-only
```

## Present version from local repo (optional)

If you want the pipeline to resolve present versions by running a command inside a
local repo checkout, set:

- `REPO_CMD_VERSION=true`
- `REPO_CHECKOUT_ROOT=/path/to/local/checkouts`

The pipeline will try `npm ls` / `npm pkg get` inside
`$REPO_CHECKOUT_ROOT/<repo>` before falling back to GitHub MCP lockfile reads.

## LangChain update planning

Process `repo_update_plan.xlsx` with LangChain to get recommended version and risk:

```bash
python -m remidio_v1 langchain-plan
```

## Automated repo remediation (low-risk only, updates + tests + PR)

Run dependency updates per repo and open PRs from the LLM plan:

```bash
python -m remidio_v1 remediation
```

Notes:
- Uses `remidio_v1/output/low_risk.xlsx` by default.
- Dedupe is per repo + package + recommended version.
- Docker/VM updates try to patch OS package versions in Dockerfiles/scripts; if not found, they are reported as skipped.

Optional settings:

- `GITHUB_TOKEN` (required for PR creation and private repos)
- `REMEDIATION_WORKDIR` (where repos are cloned)
- `REMEDIATION_SKIP_HIGH_RISK` (default true)
- `REMEDIATION_TEST_COMMAND` (override test command)

## Post-merge CircleCI trigger

After PRs are merged, trigger CircleCI pipelines per repo:

```bash
python -m remidio_v1 post-merge --report remidio_v1/output/remediation_report.json --wait
```

Optional CircleCI trigger after the LLM output is written:

```bash
export CIRCLECI_TOKEN="..."
export CIRCLECI_PROJECT_SLUG="gh/org/repo"
python -m remidio_v1 langchain-plan --trigger-circleci
```

Optional parameters (JSON string) and branch:

```bash
python -m remidio_v1 langchain-plan \
  --trigger-circleci \
  --circleci-branch "main" \
  --circleci-parameters '{"run_security_fix": true}'
```
