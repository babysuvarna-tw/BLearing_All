from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass
from typing import Iterable, Optional
from urllib.parse import quote

import httpx
import pandas as pd

from remidio_v1 import config


@dataclass
class PackageUpdate:
    package: str
    recommended_version: str
    risk_level: str
    reason: str
    environment: str
    asset_type: str
    cves: list[str]


@dataclass
class RepoResult:
    repo: str
    status: str
    branch: Optional[str]
    pr_url: Optional[str]
    details: str
    updated_packages: list[str]
    skipped_packages: list[str]


def _select_column(df: pd.DataFrame, candidates: Iterable[str]) -> str:
    for name in candidates:
        if name in df.columns:
            return name
    return ""


def _risk_rank(value: str) -> int:
    levels = {"HIGH": 3, "MEDIUM": 2, "LOW": 1, "NONE": 0, "UNKNOWN": 0}
    return levels.get((value or "").upper(), 0)


def _normalize_environment(environment: str, asset_type: str) -> str:
    env = (environment or "").upper().strip()
    if env:
        return env
    asset = (asset_type or "").upper().strip()
    if asset == "VIRTUAL_MACHINE":
        return "VM"
    if asset == "CONTAINER_IMAGE":
        return "DOCKER_IMAGE"
    if asset == "SERVERLESS":
        return "LAMBDA"
    return "UNKNOWN"


def _read_package_json(repo_dir: str) -> dict:
    path = os.path.join(repo_dir, "package.json")
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as handle:
        try:
            return json.load(handle)
        except json.JSONDecodeError:
            return {}


def _detect_package_manager(repo_dir: str) -> str:
    if os.path.exists(os.path.join(repo_dir, "pnpm-lock.yaml")):
        return "pnpm"
    if os.path.exists(os.path.join(repo_dir, "yarn.lock")):
        return "yarn"
    if os.path.exists(os.path.join(repo_dir, "package-lock.json")):
        return "npm"
    if os.path.exists(os.path.join(repo_dir, "package.json")):
        return "npm"
    return ""


def _build_repo_url(owner: str, repo: str, token: str) -> str:
    base = f"https://github.com/{owner}/{repo}.git"
    if not token:
        return base
    safe = quote(token, safe="")
    return f"https://{safe}@github.com/{owner}/{repo}.git"


def _run_command(
    cmd: list[str],
    *,
    cwd: Optional[str] = None,
    dry_run: bool = False,
) -> str:
    if dry_run:
        return ""
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        output = (result.stdout or "") + "\n" + (result.stderr or "")
        raise RuntimeError(output.strip())
    return result.stdout.strip()


def _git(cmd: list[str], *, cwd: str, dry_run: bool) -> str:
    return _run_command(["git", *cmd], cwd=cwd, dry_run=dry_run)


def _install_command(manager: str, package: str, version: str, scope: str) -> list[str]:
    target = f"{package}@{version}"
    if manager == "yarn":
        cmd = ["yarn", "add", target]
        if scope == "dev":
            cmd.append("--dev")
        if scope == "optional":
            cmd.append("--optional")
        return cmd
    if manager == "pnpm":
        cmd = ["pnpm", "add", target]
        if scope == "dev":
            cmd.append("--save-dev")
        if scope == "optional":
            cmd.append("--save-optional")
        return cmd
    cmd = ["npm", "install", target, "--save-exact"]
    if scope == "dev":
        cmd.append("--save-dev")
    if scope == "optional":
        cmd.append("--save-optional")
    return cmd


def _dependency_scope(pkg_json: dict, package: str) -> str:
    for scope, key in (
        ("dependencies", "dependencies"),
        ("dev", "devDependencies"),
        ("optional", "optionalDependencies"),
        ("peer", "peerDependencies"),
    ):
        deps = pkg_json.get(key, {})
        if isinstance(deps, dict) and package in deps:
            return scope
    return "dependencies"


def _select_test_command(
    manager: str,
    scripts: dict,
    override: str,
) -> list[str] | None:
    if override:
        return shlex.split(override)
    if not isinstance(scripts, dict):
        return None
    if "test:ci" in scripts:
        if manager == "npm":
            return ["npm", "run", "test:ci"]
        return [manager, "test:ci"]
    if "test" in scripts:
        if manager == "npm":
            return ["npm", "test"]
        return [manager, "test"]
    return None


def _create_pull_request(
    *,
    owner: str,
    repo: str,
    token: str,
    head: str,
    base: str,
    title: str,
    body: str,
) -> str:
    url = f"https://api.github.com/repos/{owner}/{repo}/pulls"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
    }
    payload = {"title": title, "head": head, "base": base, "body": body}
    response = httpx.post(url, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    return response.json().get("html_url", "")


def _create_pull_request_with_gh(
    *,
    owner: str,
    repo: str,
    head: str,
    base: str,
    title: str,
    body: str,
    cwd: str,
    dry_run: bool,
) -> str:
    if dry_run:
        return ""
    if not shutil.which("gh"):
        raise RuntimeError("gh CLI not found; install it or set GITHUB_TOKEN.")
    cmd = [
        "gh",
        "pr",
        "create",
        "--repo",
        f"{owner}/{repo}",
        "--head",
        head,
        "--base",
        base,
        "--title",
        title,
        "--body",
        body,
    ]
    output = _run_command(cmd, cwd=cwd, dry_run=dry_run)
    if not output:
        return ""
    return output.strip().splitlines()[-1]


def _iter_os_candidate_files(repo_dir: str) -> list[str]:
    candidates: list[str] = []
    skip_dirs = {
        ".git",
        "node_modules",
        "venv",
        ".venv",
        ".tox",
        ".pytest_cache",
        "__pycache__",
        "dist",
        "build",
    }
    for root, dirs, files in os.walk(repo_dir):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for name in files:
            if name == "Dockerfile" or name.startswith("Dockerfile.") or name.endswith(".dockerfile"):
                candidates.append(os.path.join(root, name))
                continue
            if name.endswith((".sh", ".yml", ".yaml")):
                candidates.append(os.path.join(root, name))
    return candidates


def _update_os_package_in_content(
    content: str, package: str, version: str
) -> tuple[str, bool]:
    if not package or not version:
        return content, False
    pkg = re.escape(package)
    updated = False

    def _replace_pin(match: re.Match) -> str:
        nonlocal updated
        updated = True
        return f"{package}{match.group('sep')}{version}"

    pattern_pin = re.compile(
        rf"(?<![\w./-]){pkg}(?P<sep>\s*(?:==|=|:)\s*)(?P<ver>[0-9][\w.+:~\-]*)"
    )
    content = pattern_pin.sub(_replace_pin, content)

    def _replace_dash(match: re.Match) -> str:
        nonlocal updated
        updated = True
        return f"{package}-{version}"

    pattern_dash = re.compile(
        rf"(?<![\w./-]){pkg}-(?P<ver>[0-9][\w.+:~\-]*)"
    )
    content = pattern_dash.sub(_replace_dash, content)

    return content, updated


def _apply_os_package_updates(
    repo_dir: str, updates: list[PackageUpdate]
) -> tuple[list[str], list[str]]:
    updated_packages: set[str] = set()
    skipped_packages: set[str] = {f"{u.package}@{u.recommended_version}" for u in updates}

    files = _iter_os_candidate_files(repo_dir)
    if not files:
        return sorted(updated_packages), sorted(skipped_packages)

    for path in files:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                content = handle.read()
        except Exception:
            continue

        new_content = content
        file_updated = False
        for update in updates:
            new_content, changed = _update_os_package_in_content(
                new_content, update.package, update.recommended_version
            )
            if changed:
                file_updated = True
                updated_packages.add(f"{update.package}@{update.recommended_version}")
                skipped_packages.discard(f"{update.package}@{update.recommended_version}")

        if file_updated and new_content != content:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(new_content)

    return sorted(updated_packages), sorted(skipped_packages)


def load_plan(path: str, *, skip_high_risk: bool) -> dict[str, list[PackageUpdate]]:
    df = pd.read_excel(path, dtype=str).fillna("")
    repo_col = _select_column(df, ["Repo", "RepoName", "repo", "repo_name"])
    pkg_col = _select_column(df, ["PackageName", "package", "package_name"])
    rec_col = _select_column(
        df, ["recommended_version", "RecommendedVersion", "recommendedVersion"]
    )
    risk_col = _select_column(df, ["risk_level", "RiskLevel", "riskLevel"])
    reason_col = _select_column(df, ["reason", "Reason", "llm_reason", "LLMReason"])
    env_col = _select_column(df, ["Environment", "environment"])
    asset_col = _select_column(df, ["AssetType", "asset_type", "assetType"])
    cve_col = _select_column(df, ["CVE", "Name", "cve"])

    if not repo_col or not pkg_col or not rec_col:
        raise ValueError("Plan file missing required columns for remediation.")

    grouped: dict[str, list[PackageUpdate]] = {}
    deduped: dict[tuple[str, str, str], PackageUpdate] = {}
    for _, row in df.iterrows():
        repo = str(row.get(repo_col, "")).strip()
        package = str(row.get(pkg_col, "")).strip()
        recommended = str(row.get(rec_col, "")).strip()
        if not repo or not package or not recommended:
            continue
        risk_level = str(row.get(risk_col, "")).strip()
        if skip_high_risk and risk_level.upper() == "HIGH":
            continue

        environment = _normalize_environment(
            str(row.get(env_col, "")).strip(), str(row.get(asset_col, "")).strip()
        )
        asset_type = str(row.get(asset_col, "")).strip()
        cve = str(row.get(cve_col, "")).strip()

        key = (repo, package, recommended)
        if key not in deduped:
            deduped[key] = PackageUpdate(
                package=package,
                recommended_version=recommended,
                risk_level=risk_level,
                reason=str(row.get(reason_col, "")).strip(),
                environment=environment,
                asset_type=asset_type,
                cves=[cve] if cve else [],
            )
        else:
            update = deduped[key]
            if cve and cve not in update.cves:
                update.cves.append(cve)
            if _risk_rank(risk_level) > _risk_rank(update.risk_level):
                update.risk_level = risk_level
            reason = str(row.get(reason_col, "")).strip()
            if reason and reason not in update.reason:
                update.reason = f"{update.reason}; {reason}" if update.reason else reason

    for (repo, _, _), update in deduped.items():
        grouped.setdefault(repo, []).append(update)
    return grouped


def remediate_repo(
    *,
    repo: str,
    updates: list[PackageUpdate],
    workdir: str,
    owner: str,
    base_branch: str,
    token: str,
    branch_prefix: str,
    skip_tests: bool,
    test_command: str,
    dry_run: bool,
) -> RepoResult:
    repo_dir = os.path.join(workdir, repo)
    os.makedirs(workdir, exist_ok=True)
    updated_packages: list[str] = []
    skipped_packages: list[str] = []

    try:
        if not os.path.isdir(repo_dir):
            repo_url = _build_repo_url(owner, repo, token)
            _run_command(["git", "clone", repo_url, repo_dir], dry_run=dry_run)

        _git(["fetch", "origin"], cwd=repo_dir, dry_run=dry_run)
        _git(["checkout", base_branch], cwd=repo_dir, dry_run=dry_run)
        _git(["pull", "--ff-only", "origin", base_branch], cwd=repo_dir, dry_run=dry_run)

        safe_repo = repo.replace("/", "-")
        timestamp = time.strftime("%Y%m%d%H%M%S")
        branch = f"{branch_prefix}/{safe_repo}-{timestamp}".strip("/")
        _git(["checkout", "-b", branch], cwd=repo_dir, dry_run=dry_run)

        node_updates = [u for u in updates if u.environment == "LAMBDA"]
        os_updates = [u for u in updates if u.environment in {"DOCKER_IMAGE", "VM"}]
        other_updates = [
            u for u in updates if u.environment not in {"LAMBDA", "DOCKER_IMAGE", "VM"}
        ]
        skipped_packages.extend(
            [f"{u.package}@{u.recommended_version}" for u in other_updates]
        )

        manager = _detect_package_manager(repo_dir) if node_updates else ""
        if node_updates and not manager and not os_updates:
            return RepoResult(
                repo=repo,
                status="skipped",
                branch=None,
                pr_url=None,
                details="Unsupported repo (no Node package manager detected).",
                updated_packages=updated_packages,
                skipped_packages=skipped_packages,
            )

        node_applied = False
        if node_updates and manager:
            pkg_json = _read_package_json(repo_dir)
            for update in node_updates:
                scope = _dependency_scope(pkg_json, update.package)
                cmd = _install_command(
                    manager, update.package, update.recommended_version, scope
                )
                _run_command(cmd, cwd=repo_dir, dry_run=dry_run)
                updated_packages.append(f"{update.package}@{update.recommended_version}")
                node_applied = True
        elif node_updates and not manager:
            skipped_packages.extend(
                [f"{u.package}@{u.recommended_version}" for u in node_updates]
            )

        if os_updates:
            os_updated, os_skipped = _apply_os_package_updates(repo_dir, os_updates)
            updated_packages.extend(os_updated)
            skipped_packages.extend(os_skipped)

        changes = _git(["status", "--porcelain"], cwd=repo_dir, dry_run=dry_run)
        if not changes.strip():
            return RepoResult(
                repo=repo,
                status="no_changes",
                branch=None,
                pr_url=None,
                details="No applicable changes found for this repo.",
                updated_packages=sorted(set(updated_packages)),
                skipped_packages=sorted(set(skipped_packages)),
            )

        if node_applied and not skip_tests and manager:
            pkg_json = _read_package_json(repo_dir)
            scripts = pkg_json.get("scripts", {}) if isinstance(pkg_json, dict) else {}
            test_cmd = _select_test_command(manager, scripts, test_command)
            if test_cmd:
                _run_command(test_cmd, cwd=repo_dir, dry_run=dry_run)

        _git(["add", "-A"], cwd=repo_dir, dry_run=dry_run)
        _git(
            ["commit", "-m", "chore(remedio): apply low-risk updates"],
            cwd=repo_dir,
            dry_run=dry_run,
        )
        _git(["push", "-u", "origin", branch], cwd=repo_dir, dry_run=dry_run)

        pr_url = ""
        pr_error = ""
        lines = ["## Updates"]
        for item in updates:
            env = item.environment or "UNKNOWN"
            lines.append(
                f"- {item.package} → {item.recommended_version} "
                f"({item.risk_level or 'UNKNOWN'}, {env})"
            )
        if updated_packages:
            lines.extend(["", "## Applied", *[f"- {pkg}" for pkg in sorted(set(updated_packages))]])
        if skipped_packages:
            lines.extend(["", "## Skipped", *[f"- {pkg}" for pkg in sorted(set(skipped_packages))]])
        lines.extend(["", "## Tests", "Auto-run" if not skip_tests else "Skipped"])
        pr_body = "\n".join(lines).strip()
        if token:
            pr_url = _create_pull_request(
                owner=owner,
                repo=repo,
                token=token,
                head=branch,
                base=base_branch,
                title="chore(remedio): low-risk updates",
                body=pr_body,
            )
        else:
            try:
                pr_url = _create_pull_request_with_gh(
                    owner=owner,
                    repo=repo,
                    head=branch,
                    base=base_branch,
                    title="chore(remedio): low-risk updates",
                    body=pr_body,
                    cwd=repo_dir,
                    dry_run=dry_run,
                )
            except Exception as exc:
                pr_error = " ".join(str(exc).strip().splitlines())

        return RepoResult(
            repo=repo,
            status="ok",
            branch=branch,
            pr_url=pr_url or None,
            details=(
                "Applied low-risk updates and pushed branch."
                if not pr_error
                else f"Applied low-risk updates and pushed branch. PR not created: {pr_error}"
            ),
            updated_packages=sorted(set(updated_packages)),
            skipped_packages=sorted(set(skipped_packages)),
        )
    except Exception as exc:
        return RepoResult(
            repo=repo,
            status="failed",
            branch=None,
            pr_url=None,
            details=str(exc),
            updated_packages=sorted(set(updated_packages)),
            skipped_packages=sorted(set(skipped_packages)),
        )


def run_remediation(
    *,
    plan_path: str,
    workdir: str,
    owner: str,
    base_branch: str,
    token: str,
    branch_prefix: str,
    skip_high_risk: bool,
    skip_tests: bool,
    test_command: str,
    dry_run: bool,
    report_path: Optional[str] = None,
) -> list[RepoResult]:
    grouped = load_plan(plan_path, skip_high_risk=skip_high_risk)
    results: list[RepoResult] = []

    for repo, updates in grouped.items():
        scoped_updates = updates
        if not scoped_updates:
            results.append(
                RepoResult(
                    repo=repo,
                    status="skipped",
                    branch=None,
                    pr_url=None,
                    details="No low-risk updates found for this repo.",
                    updated_packages=[],
                    skipped_packages=[],
                )
            )
            continue

        result = remediate_repo(
            repo=repo,
            updates=scoped_updates,
            workdir=workdir,
            owner=owner,
            base_branch=base_branch,
            token=token,
            branch_prefix=branch_prefix,
            skip_tests=skip_tests,
            test_command=test_command,
            dry_run=dry_run,
        )
        results.append(result)

    if report_path:
        parent = os.path.dirname(report_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        payload = [
            {
                "repo": item.repo,
                "status": item.status,
                "branch": item.branch,
                "pr_url": item.pr_url,
                "details": item.details,
                "updated_packages": item.updated_packages,
                "skipped_packages": item.skipped_packages,
            }
            for item in results
        ]
        with open(report_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)

    return results
