"""CLI: Trigger CircleCI after PRs from remediation are merged."""
from __future__ import annotations

import argparse
import json
import os
import re
import time

import httpx

from remidio_v1 import config
from remidio_v1.langchain_plan import trigger_circleci_pipeline


def _parse_pr_url(url: str) -> tuple[str, str, int] | None:
    match = re.search(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
    if not match:
        return None
    return match.group(1), match.group(2), int(match.group(3))


def _get_pr(owner: str, repo: str, number: int, token: str) -> dict:
    url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{number}"
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = httpx.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()


def _get_circleci_workflows(token: str, pipeline_id: str) -> list[dict]:
    url = f"https://circleci.com/api/v2/pipeline/{pipeline_id}/workflow"
    headers = {"Circle-Token": token}
    response = httpx.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json().get("items", [])


def _wait_for_workflows(
    token: str,
    pipeline_id: str,
    *,
    poll_interval: int,
    timeout: int,
) -> list[dict]:
    pending = {"running", "queued", "on_hold"}
    start = time.time()
    while True:
        workflows = _get_circleci_workflows(token, pipeline_id)
        if workflows and all(item.get("status") not in pending for item in workflows):
            return workflows
        if time.time() - start > timeout:
            return workflows
        time.sleep(poll_interval)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trigger CircleCI after PRs are merged"
    )
    parser.add_argument(
        "--report",
        default=config.REMEDIATION_REPORT_PATH,
        help="Path to remediation_report.json",
    )
    parser.add_argument(
        "--github-token",
        default=config.GITHUB_TOKEN,
        help="GitHub token to read PR status",
    )
    parser.add_argument(
        "--circleci-token",
        default=config.CIRCLECI_TOKEN,
        help="CircleCI token",
    )
    parser.add_argument(
        "--circleci-branch",
        default=config.CIRCLECI_BRANCH,
        help="CircleCI branch override (optional)",
    )
    parser.add_argument(
        "--wait",
        action="store_true",
        help="Wait for CircleCI workflows to finish",
    )
    parser.add_argument(
        "--poll-interval",
        type=int,
        default=30,
        help="Polling interval (seconds)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=1800,
        help="Timeout for waiting (seconds)",
    )
    parser.add_argument(
        "--output",
        default=os.path.join(config.OUTPUT_DIR, "circleci_report.json"),
        help="Path for CircleCI report JSON",
    )

    args = parser.parse_args()

    report_path = os.path.abspath(args.report)
    if not os.path.exists(report_path):
        raise FileNotFoundError(f"Missing report file: {report_path}")
    if not args.circleci_token:
        raise RuntimeError("CIRCLECI_TOKEN is required to trigger pipelines.")

    with open(report_path, "r", encoding="utf-8") as handle:
        data = json.load(handle)

    results: list[dict] = []
    for item in data:
        pr_url = (item or {}).get("pr_url") or ""
        parsed = _parse_pr_url(pr_url)
        if not parsed:
            continue
        owner, repo, number = parsed
        pr_info = _get_pr(owner, repo, number, args.github_token)
        merged_at = pr_info.get("merged_at")
        if not merged_at:
            continue

        project_slug = f"gh/{owner}/{repo}"
        response = trigger_circleci_pipeline(
            token=args.circleci_token,
            project_slug=project_slug,
            branch=args.circleci_branch or None,
            parameters=None,
        )
        pipeline_id = response.get("id", "")

        workflows: list[dict] = []
        if args.wait and pipeline_id:
            workflows = _wait_for_workflows(
                args.circleci_token,
                pipeline_id,
                poll_interval=args.poll_interval,
                timeout=args.timeout,
            )

        results.append(
            {
                "repo": repo,
                "pr_url": pr_url,
                "merged_at": merged_at,
                "pipeline_id": pipeline_id,
                "workflows": workflows,
            }
        )

    output_path = os.path.abspath(args.output)
    output_parent = os.path.dirname(output_path)
    if output_parent:
        os.makedirs(output_parent, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2, sort_keys=True)

    print(f"Done. CircleCI report written to: {output_path}")


if __name__ == "__main__":
    main()
