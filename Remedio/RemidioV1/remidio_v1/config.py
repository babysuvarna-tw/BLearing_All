from __future__ import annotations

import os

from dotenv import load_dotenv

# Root of remidio_v1 package; all default paths live under this
_REMEDIO_ROOT = os.path.dirname(os.path.abspath(__file__))

# Load .env from package root so config is self-contained
load_dotenv(os.path.join(_REMEDIO_ROOT, ".env"))


def _as_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y"}


ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307")

GITHUB_MCP_URL = os.getenv("GITHUB_MCP_URL", "https://api.githubcopilot.com/mcp/readonly")
GIT_MCP_TOKEN = os.getenv("GIT_MCP_TOKEN", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_OWNER = os.getenv("GITHUB_OWNER", "")
GITHUB_DEFAULT_BRANCH = os.getenv("GITHUB_DEFAULT_BRANCH", "main")

# All paths default under remidio_v1
WIZ_INPUT = os.getenv("WIZ_INPUT", os.path.join(_REMEDIO_ROOT, "data", "WizIssues.csv"))
OUTPUT_DIR = os.getenv("OUTPUT_DIR", os.path.join(_REMEDIO_ROOT, "output"))
LLM_CACHE_PATH = os.getenv(
    "LLM_CACHE_PATH", os.path.join(OUTPUT_DIR, "llm_cache.json")
)
REPO_CHECKOUT_ROOT = os.getenv("REPO_CHECKOUT_ROOT", os.path.join(_REMEDIO_ROOT, "repos"))
REPO_CMD_VERSION = _as_bool(os.getenv("REPO_CMD_VERSION", ""))

GOOGLE_SHEET_URL = os.getenv("GOOGLE_SHEET_URL", "")
GOOGLE_SHEET_TAB = os.getenv("GOOGLE_SHEET_TAB", "")
GOOGLE_SHEET_OUTPUT_TAB = os.getenv("GOOGLE_SHEET_OUTPUT_TAB", "Remidio_Clean")
GOOGLE_SERVICE_ACCOUNT_FILE = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "")

REPO_UPDATE_PLAN_INPUT = os.getenv(
    "REPO_UPDATE_PLAN_INPUT", os.path.join(OUTPUT_DIR, "repo_update_plan.xlsx")
)
REPO_UPDATE_PLAN_OUTPUT = os.getenv(
    "REPO_UPDATE_PLAN_OUTPUT",
    os.path.join(OUTPUT_DIR, "repo_update_plan_llm.xlsx"),
)
REPO_UPDATE_PLAN_CACHE = os.getenv(
    "REPO_UPDATE_PLAN_CACHE",
    os.path.join(OUTPUT_DIR, "repo_update_plan_cache.json"),
)
REMEDIATION_PLAN_PATH = os.getenv(
    "REMEDIATION_PLAN_PATH", os.path.join(OUTPUT_DIR, "low_risk.xlsx")
)
REMEDIATION_WORKDIR = os.getenv(
    "REMEDIATION_WORKDIR", os.path.join(OUTPUT_DIR, "remediation_workdir")
)
REMEDIATION_BRANCH_PREFIX = os.getenv("REMEDIATION_BRANCH_PREFIX", "remidio/auto")
REMEDIATION_SKIP_HIGH_RISK = _as_bool(
    os.getenv("REMEDIATION_SKIP_HIGH_RISK", "true")
)
REMEDIATION_TEST_COMMAND = os.getenv("REMEDIATION_TEST_COMMAND", "")
REMEDIATION_REPORT_PATH = os.getenv(
    "REMEDIATION_REPORT_PATH", os.path.join(OUTPUT_DIR, "remediation_report.json")
)

CIRCLECI_TOKEN = os.getenv("CIRCLECI_TOKEN", "")
CIRCLECI_PROJECT_SLUG = os.getenv("CIRCLECI_PROJECT_SLUG", "")
CIRCLECI_BRANCH = os.getenv("CIRCLECI_BRANCH", "")
CIRCLECI_PARAMETERS = os.getenv("CIRCLECI_PARAMETERS", "")
