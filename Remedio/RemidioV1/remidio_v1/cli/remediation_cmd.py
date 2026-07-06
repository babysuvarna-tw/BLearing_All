"""CLI: Apply LLM-recommended dependency updates and open PRs."""
from __future__ import annotations

import argparse
import os

from remidio_v1 import config
from remidio_v1.repo_remediator import run_remediation


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Apply LLM-recommended dependency updates and open PRs"
    )
    parser.add_argument(
        "--plan",
        default=config.REMEDIATION_PLAN_PATH,
        help="Path to repo_update_plan_llm.xlsx",
    )
    parser.add_argument(
        "--workdir",
        default=config.REMEDIATION_WORKDIR,
        help="Directory to clone repos into",
    )
    parser.add_argument(
        "--owner",
        default=config.GITHUB_OWNER,
        help="GitHub org/user name",
    )
    parser.add_argument(
        "--base-branch",
        default=config.GITHUB_DEFAULT_BRANCH,
        help="Base branch for PRs",
    )
    parser.add_argument(
        "--token",
        default=config.GITHUB_TOKEN,
        help="GitHub token for clone and PR creation",
    )
    parser.add_argument(
        "--include-high-risk",
        action="store_true",
        help="Include HIGH risk updates",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip running tests",
    )
    parser.add_argument(
        "--test-command",
        default=config.REMEDIATION_TEST_COMMAND,
        help="Override test command (e.g. 'npm test')",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print intent without running git or package commands",
    )
    parser.add_argument(
        "--report",
        default=config.REMEDIATION_REPORT_PATH,
        help="Path to JSON report",
    )

    args = parser.parse_args()

    plan_path = os.path.abspath(args.plan)
    workdir = os.path.abspath(args.workdir)
    report_path = os.path.abspath(args.report)

    run_remediation(
        plan_path=plan_path,
        workdir=workdir,
        owner=args.owner,
        base_branch=args.base_branch,
        token=args.token,
        branch_prefix=config.REMEDIATION_BRANCH_PREFIX,
        skip_high_risk=False if args.include_high_risk else config.REMEDIATION_SKIP_HIGH_RISK,
        skip_tests=args.skip_tests,
        test_command=args.test_command,
        dry_run=args.dry_run,
        report_path=report_path,
    )

    print(f"Done. Report written to: {report_path}")
