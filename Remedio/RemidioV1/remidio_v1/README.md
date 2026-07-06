# Remidio V1 – Base Version (AVR POC)

AI-driven remediation pipeline based on `WizIssues.csv`. All code, config, and default paths live **inside** `remidio_v1`.

## Layout (everything under remidio_v1)

```
remidio_v1/
  .env                    # Config (copy from .env.example)
  config.py               # Env and path defaults (all under remidio_v1)
  data/                   # Default input: put WizIssues.csv here
  output/                 # Pipeline outputs (default)
  repos/                  # Local repo checkouts (optional, for REPO_CMD_VERSION)
  cli/
    pipeline_cmd.py       # CLI: pipeline
    langchain_cmd.py      # CLI: langchain-plan
    remediation_cmd.py    # CLI: remediation
    post_merge_cmd.py     # CLI: post-merge
  pipeline.py             # Main pipeline logic
  repo_mapper.py          # Clean/dedup/update-plan + file writing
  repo_lambda_groups.py   # Lambda → repo mapping
  mcp_github.py           # GitHub MCP (read-only)
  llm.py                  # LLM recommendation + risk
  langchain_plan.py       # LangChain plan + CircleCI trigger
  repo_remediator.py      # Apply updates, tests, open PRs
  risk.py                 # Version parsing (used by repo_mapper)
  __main__.py             # Entry: python -m remidio_v1 <command>
```

## What this version does

1. **Repo mapping (Lambda)** using `repo_lambda_groups.py` and CloudProviderURL/AssetName  
2. **Deduplicate by CVE** (one row per CVE)  
3. **Present version** from repo lockfiles (Lambda) or Wiz Version (VM/Container)  
4. **LLM recommended version + risk_level** (cached by CVE)  
5. **Split into low/high risk XLS** and Jira placeholder cards  

## Requirements

```bash
cd RemidioV1
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Configuration

- Copy `remidio_v1/.env.example` to `remidio_v1/.env` and set:
  - `ANTHROPIC_API_KEY`
  - `GITHUB_MCP_URL`, `GIT_MCP_TOKEN`, `GITHUB_OWNER`
- All default paths are under `remidio_v1/` (e.g. `remidio_v1/output`, `remidio_v1/data`).

## Run (from project root RemidioV1)

Single entry point:

```bash
# Main pipeline (default input: remidio_v1/data/WizIssues.csv, output: remidio_v1/output)
python -m remidio_v1 pipeline

# Override paths
python -m remidio_v1 pipeline --input remidio_v1/data/WizIssues.csv --output-dir remidio_v1/output
```

Prep-only (repo mapping, no LLM):

```bash
python -m remidio_v1 pipeline --input remidio_v1/data/WizIssues.csv --output-dir remidio_v1/output --prep-only
```

LangChain update planning:

```bash
python -m remidio_v1 langchain-plan
```

Remediation (low-risk only, updates + PRs):

```bash
python -m remidio_v1 remediation
```

Notes:
- Uses `remidio_v1/output/low_risk.xlsx` by default.
- Dedupe is per repo + package + recommended version.
- Docker/VM updates try to patch OS package versions in Dockerfiles/scripts; if not found, they are reported as skipped.

Post-merge CircleCI:

```bash
python -m remidio_v1 post-merge --report remidio_v1/output/remediation_report.json --wait
```

## Output (default: remidio_v1/output/)

```
output/
  remidio_clean.xlsx
  remidio_clean_dedup.xlsx
  repo_update_plan.xlsx
  repo_update_plan_cache.json
  repo_update_plan_llm.xlsx
  llm_cache.json
  low_risk.xlsx
  high_risk.xlsx
  remediation_report.json
  jira_cards/
    high/
    low/
```

## Optional: present version from local repo

- `REPO_CMD_VERSION=true`
- `REPO_CHECKOUT_ROOT` default: `remidio_v1/repos`

Then the pipeline uses `npm ls` / `npm pkg get` in `remidio_v1/repos/<repo>` before falling back to GitHub MCP lockfiles.

## File roles

| File | Role |
|------|------|
| `config.py` | Env and path defaults (all under remidio_v1) |
| `cli/pipeline_cmd.py` | CLI for main pipeline |
| `cli/langchain_cmd.py` | CLI for LangChain plan |
| `cli/remediation_cmd.py` | CLI for remediation + PRs |
| `cli/post_merge_cmd.py` | CLI for post-merge CircleCI |
| `pipeline.py` | Pipeline: load → clean/dedup/plan → versions → LLM → risk → XLS + Jira |
| `repo_mapper.py` | Clean/dedup/update-plan + write_dataframe_files |
| `repo_lambda_groups.py` | Lambda → repo map |
| `mcp_github.py` | GitHub MCP get_file_contents (read-only) |
| `llm.py` | LLM recommend_version + risk_level |
| `langchain_plan.py` | LangChain run_repo_update_plan + trigger_circleci_pipeline |
| `repo_remediator.py` | Clone, install, test, commit, push, open PR |
