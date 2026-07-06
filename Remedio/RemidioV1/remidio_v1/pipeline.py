from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Optional

import pandas as pd
import yaml

from remidio_v1 import config
from remidio_v1.llm import build_llm_client
from remidio_v1.mcp_github import GitHubMCPClient
from remidio_v1.repo_mapper import (
    build_clean_dataframe,
    build_repo_update_plan,
    dedupe_by_repo_cve,
    extract_lambda_name,
    map_repo_from_asset_name,
    write_dataframe_files,
)


PIPELINE_REQUIRED_COLUMNS = {
    "Name",
    "DetailedName",
    "Version",
    "FixedVersion",
    "Link",
    "AssetType",
    "LocationPath",
    "AssetName",
}


def _normalize_column(value: str) -> str:
    return value.strip() if isinstance(value, str) else ""


def _clear_pipeline_outputs(output_dir: str) -> None:
    generated_files = [
        "remidio_clean.csv",
        "remidio_clean.xlsx",
        "remidio_clean_dedup.csv",
        "remidio_clean_dedup.xlsx",
        "repo_update_plan.csv",
        "repo_update_plan.xlsx",
        "low_risk.xlsx",
        "high_risk.xlsx",
    ]
    for filename in generated_files:
        path = os.path.join(output_dir, filename)
        if os.path.exists(path):
            os.remove(path)

    jira_dir = os.path.join(output_dir, "jira_cards")
    if os.path.isdir(jira_dir):
        shutil.rmtree(jira_dir, ignore_errors=True)

    cache_path = config.LLM_CACHE_PATH
    if cache_path and os.path.abspath(cache_path).startswith(os.path.abspath(output_dir)):
        if os.path.exists(cache_path):
            os.remove(cache_path)


def _load_input_dataframe(
    input_path: Optional[str],
    sheet_url: Optional[str],
    sheet_tab: Optional[str],
    service_account_file: Optional[str],
) -> pd.DataFrame:
    if sheet_url:
        try:
            from remidio_v1.google_sheets import load_sheet_as_dataframe
        except ImportError as exc:
            raise RuntimeError(
                "Google Sheets support is not available (missing remidio_v1.google_sheets). "
                "Use a CSV input or add google_sheets.py."
            ) from exc
        if not service_account_file:
            raise ValueError("GOOGLE_SERVICE_ACCOUNT_FILE is required for Google Sheets.")
        return load_sheet_as_dataframe(
            sheet_url_or_id=sheet_url,
            worksheet_name=sheet_tab,
            service_account_file=service_account_file,
        )
    if not input_path:
        raise ValueError("Input path is required when Google Sheets is not provided.")
    return pd.read_csv(input_path, dtype=str).fillna("")


def _load_llm_cache(path: str) -> dict[str, dict[str, str]]:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}


def _save_llm_cache(path: str, cache: dict[str, dict[str, str]]) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(cache, handle, indent=2, sort_keys=True)


def _environment_from_asset_type(asset_type: str) -> str:
    asset_type = (asset_type or "").upper()
    if asset_type == "VIRTUAL_MACHINE":
        return "VM"
    if asset_type == "CONTAINER_IMAGE":
        return "DOCKER_IMAGE"
    if asset_type == "SERVERLESS":
        return "LAMBDA"
    return "UNKNOWN"


def _parse_package_lock(content: str, package: str) -> Optional[str]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return None

    packages = data.get("packages") or {}
    key = f"node_modules/{package}"
    if key in packages and isinstance(packages[key], dict):
        return packages[key].get("version")

    deps = data.get("dependencies") or {}
    if package in deps and isinstance(deps[package], dict):
        return deps[package].get("version")
    return None


def _parse_yarn_lock(content: str, package: str) -> Optional[str]:
    lines = content.splitlines()
    for idx, line in enumerate(lines):
        header = line.rstrip()
        if not header.endswith(":"):
            continue
        header = header[:-1].strip()
        # Yarn v1 may quote and list multiple specs in one line.
        # Example: "tar@^6.2.0", "tar@^6.1.0":
        specs = [
            part.strip().strip('"').strip("'")
            for part in header.split(",")
            if part.strip()
        ]
        if any(spec.startswith(f"{package}@") for spec in specs):
            # find the next "version" line
            for j in range(idx + 1, min(idx + 15, len(lines))):
                if lines[j].lstrip().startswith("version "):
                    return lines[j].split("version", 1)[1].strip().strip('"')
    return None


def _parse_pnpm_lock(content: str, package: str) -> Optional[str]:
    try:
        data = yaml.safe_load(content)
    except Exception:
        return None

    # pnpm-lock.yaml usually has "packages" or "snapshots"
    for section in ("packages", "snapshots"):
        values = data.get(section) if isinstance(data, dict) else None
        if not isinstance(values, dict):
            continue
        for key in values.keys():
            # keys look like "/package/1.2.3" or "/@scope/pkg/1.2.3"
            if f"/{package}/" in key:
                parts = key.split("/")
                if parts:
                    return parts[-1]
    return None


def _resolve_current_version_from_repo(repo_dir: str, package: str) -> Optional[str]:
    if not repo_dir or not package:
        return None
    if not os.path.isdir(repo_dir):
        return None
    if not os.path.exists(os.path.join(repo_dir, "package.json")):
        return None

    def _run(cmd: list[str]) -> Optional[str]:
        try:
            result = subprocess.run(
                cmd,
                cwd=repo_dir,
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return None
        if result.returncode != 0:
            return None
        return result.stdout.strip()

    raw = _run(["npm", "ls", package, "--json"])
    if raw:
        try:
            data = json.loads(raw)
            dep = (data.get("dependencies") or {}).get(package)
            if isinstance(dep, dict):
                version = dep.get("version")
                if isinstance(version, str) and version.strip():
                    return version.strip()
        except json.JSONDecodeError:
            pass

    for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        raw = _run(["npm", "pkg", "get", f"{section}.{package}"])
        if not raw:
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(value, str) and value.strip() and value != "null":
            return value.strip().strip('"')
    return None


def _parse_package_json_version(content: str, package: str) -> Optional[str]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return None
    for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        deps = data.get(key)
        if isinstance(deps, dict) and package in deps:
            value = deps.get(package)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def _resolve_current_version(
    *,
    client: GitHubMCPClient,
    repo: str,
    package: str,
    location_path: str,
) -> Optional[str]:
    if not repo or not package or not config.GITHUB_OWNER:
        return None

    owner = config.GITHUB_OWNER
    ref = config.GITHUB_DEFAULT_BRANCH or None

    if config.REPO_CMD_VERSION:
        repo_dir = os.path.join(config.REPO_CHECKOUT_ROOT, repo)
        repo_version = _resolve_current_version_from_repo(repo_dir, package)
        if repo_version:
            return repo_version

    # If Wiz provides a lockfile path, prefer it.
    if location_path:
        path = location_path.lstrip("/")
        if "node_modules/" in path:
            path = ""
        elif path.endswith("package.json"):
            content = client.get_file_contents(owner=owner, repo=repo, path=path, ref=ref)
            if content:
                version = _parse_package_json_version(content, package)
                if version:
                    return version

        if path:
            content = client.get_file_contents(owner=owner, repo=repo, path=path, ref=ref)
            if content:
                if path.endswith("package-lock.json"):
                    return _parse_package_lock(content, package)
                if path.endswith("yarn.lock"):
                    return _parse_yarn_lock(content, package)
                if path.endswith("pnpm-lock.yaml"):
                    return _parse_pnpm_lock(content, package)

    # Fallback to common repo root files.
    for path in ("package-lock.json", "yarn.lock", "pnpm-lock.yaml"):
        content = client.get_file_contents(owner=owner, repo=repo, path=path, ref=ref)
        if not content:
            continue
        if path.endswith("package-lock.json"):
            version = _parse_package_lock(content, package)
        elif path.endswith("yarn.lock"):
            version = _parse_yarn_lock(content, package)
        else:
            version = _parse_pnpm_lock(content, package)
        if version:
            return version

    # Search repo tree for lockfiles (monorepos)
    tree_paths = client.list_repo_tree_paths(owner=owner, repo=repo, ref=ref, limit=1000)
    if tree_paths:
        lock_suffixes = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml")
        seen: set[str] = set()
        for suffix in lock_suffixes:
            for path in tree_paths:
                if path in seen or "node_modules/" in path:
                    continue
                if path.endswith(suffix):
                    seen.add(path)
                    content = client.get_file_contents(
                        owner=owner, repo=repo, path=path, ref=ref
                    )
                    if not content:
                        continue
                    if path.endswith("package-lock.json"):
                        version = _parse_package_lock(content, package)
                    elif path.endswith("yarn.lock"):
                        version = _parse_yarn_lock(content, package)
                    else:
                        version = _parse_pnpm_lock(content, package)
                    if version:
                        return version

    # Fallback to repo root package.json (may return a range)
    content = client.get_file_contents(owner=owner, repo=repo, path="package.json", ref=ref)
    if content:
        return _parse_package_json_version(content, package)

    # Final fallback: search for package.json in tree (may return a range)
    if tree_paths:
        for path in tree_paths:
            if path.endswith("package.json") and "node_modules/" not in path:
                content = client.get_file_contents(
                    owner=owner, repo=repo, path=path, ref=ref
                )
                if content:
                    version = _parse_package_json_version(content, package)
                    if version:
                        return version
    return None


def run_pipeline(
    input_path: Optional[str],
    output_dir: str,
    *,
    sheet_url: Optional[str] = None,
    sheet_tab: Optional[str] = None,
    output_sheet_tab: Optional[str] = None,
    service_account_file: Optional[str] = None,
    sheet_only: bool = False,
    prep_only: bool = False,
) -> None:
    _clear_pipeline_outputs(output_dir)
    df = _load_input_dataframe(input_path, sheet_url, sheet_tab, service_account_file)

    if "AssetName" not in df.columns:
        if "CloudProviderURL" in df.columns:
            df["AssetName"] = df["CloudProviderURL"].apply(extract_lambda_name).fillna("")
        else:
            raise ValueError("Missing required column: AssetName")

    clean_df = build_clean_dataframe(df)
    clean_dedup = dedupe_by_repo_cve(clean_df)
    update_plan = build_repo_update_plan(clean_df)

    lambda_series = df["AssetName"].apply(extract_lambda_name).fillna("")
    if "LambdaFunctionName" not in clean_dedup.columns:
        if "AssetName" in clean_dedup.columns:
            insert_at = clean_dedup.columns.get_loc("AssetName") + 1
            clean_dedup.insert(
                insert_at,
                "LambdaFunctionName",
                lambda_series.loc[clean_dedup.index],
            )
        else:
            clean_dedup["LambdaFunctionName"] = lambda_series.loc[clean_dedup.index]

    write_dataframe_files(clean_df, output_dir, "remidio_clean", create_csv=False)
    write_dataframe_files(clean_dedup, output_dir, "remidio_clean_dedup", create_csv=False)
    write_dataframe_files(update_plan, output_dir, "repo_update_plan", create_csv=False)
    if sheet_url and output_sheet_tab:
        try:
            from remidio_v1.google_sheets import write_dataframe_to_sheet
        except ImportError as exc:
            raise RuntimeError(
                "Google Sheets support is not available (missing remidio_v1.google_sheets). "
                "Remove --sheet-url/--output-sheet-tab or add google_sheets.py."
            ) from exc
        if not service_account_file:
            raise ValueError("GOOGLE_SERVICE_ACCOUNT_FILE is required for Google Sheets.")
        write_dataframe_to_sheet(
            sheet_url_or_id=sheet_url,
            worksheet_name=output_sheet_tab,
            df=clean_df,
            service_account_file=service_account_file,
        )

    if sheet_only or prep_only:
        return

    missing = PIPELINE_REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    # Normalize columns we will use
    df["CVE"] = df["Name"].apply(_normalize_column)
    df["PackageName"] = df["DetailedName"].apply(_normalize_column)
    df["CurrentVersion"] = df["Version"].apply(_normalize_column)
    df["FixedVersion"] = df["FixedVersion"].apply(_normalize_column)
    df["AdvisoryLink"] = df["Link"].apply(_normalize_column)
    df["LocationPath"] = df["LocationPath"].apply(_normalize_column)

    # Environment classification
    df["Environment"] = df["AssetType"].apply(_environment_from_asset_type)
    df = df[df["Environment"].isin(["VM", "DOCKER_IMAGE", "LAMBDA"])]

    # Repo mapping (Lambda only)
    df["LambdaFunctionName"] = df["AssetName"].apply(_normalize_column)
    df["RepoName"] = df["AssetName"].apply(map_repo_from_asset_name).fillna("Not Mapped")

    # Deduplicate by CVE only (as requested)
    df = df.drop_duplicates(subset=["CVE"])

    llm_cache = _load_llm_cache(config.LLM_CACHE_PATH)
    llm = build_llm_client()
    github_client = GitHubMCPClient(config.GITHUB_MCP_URL)

    recommended_versions = []
    reasons = []
    risk_levels = []
    high_risk_flags = []
    repo_current_versions = []

    for _, row in df.iterrows():
        cve = row["CVE"]
        package = row["PackageName"]
        env = row["Environment"]

        current_version = row["CurrentVersion"]

        # For Lambda, try to resolve actual version from repo (via MCP)
        repo_current_version = ""
        if env == "LAMBDA" and row["RepoName"] != "Not Mapped":
            repo_version = _resolve_current_version(
                client=github_client,
                repo=row["RepoName"],
                package=package,
                location_path=row["LocationPath"],
            )
            if repo_version:
                repo_current_version = repo_version
                current_version = repo_version

        # LLM recommended version (cache by CVE only)
        if cve in llm_cache and llm_cache[cve].get("risk_level"):
            rec = llm_cache[cve].get("recommended_version", "")
            reason = llm_cache[cve].get("reason", "cached")
            risk_level = llm_cache[cve].get("risk_level", "")
        else:
            rec, reason, risk_level = llm.recommend_version(
                cve=cve,
                package_name=package,
                current_version=current_version,
                fixed_version=row["FixedVersion"],
                advisory_url=row["AdvisoryLink"],
                environment=env,
            )
            llm_cache[cve] = {
                "recommended_version": rec,
                "reason": reason,
                "risk_level": risk_level,
            }

        risk_level = (risk_level or "UNKNOWN").upper()
        high_risk = risk_level == "HIGH"

        recommended_versions.append(rec)
        reasons.append(reason)
        risk_levels.append(risk_level)
        high_risk_flags.append(high_risk)
        repo_current_versions.append(repo_current_version)

        df.loc[df["CVE"] == cve, "CurrentVersion"] = current_version

    _save_llm_cache(config.LLM_CACHE_PATH, llm_cache)

    df["RecommendedVersion"] = recommended_versions
    df["LLMReason"] = reasons
    df["RiskLevel"] = risk_levels
    df["HighBreakingRisk"] = high_risk_flags
    df["PresentVersionInRepo"] = repo_current_versions

    os.makedirs(output_dir, exist_ok=True)

    # Split outputs
    low_risk = df[df["HighBreakingRisk"] == False]  # noqa: E712
    high_risk = df[df["HighBreakingRisk"] == True]  # noqa: E712

    low_path = os.path.join(output_dir, "low_risk.xlsx")
    high_path = os.path.join(output_dir, "high_risk.xlsx")

    low_risk.to_excel(low_path, index=False)
    high_risk.to_excel(high_path, index=False)

    # Jira placeholder cards
    _write_jira_cards(low_risk, high_risk, output_dir)


def _write_jira_cards(low_risk: pd.DataFrame, high_risk: pd.DataFrame, output_dir: str) -> None:
    high_dir = os.path.join(output_dir, "jira_cards", "high")
    low_dir = os.path.join(output_dir, "jira_cards", "low")
    os.makedirs(high_dir, exist_ok=True)
    os.makedirs(low_dir, exist_ok=True)

    # High risk: one card per CVE
    for _, row in high_risk.iterrows():
        cve = row.get("CVE") or "UNKNOWN"
        filename = cve.replace("/", "_")
        path = os.path.join(high_dir, f"{filename}.md")
        content = _jira_card_content(row, pr_hint="TBD (High-risk → isolated PR)")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)

    # Low risk: one card per repo (bulk PR)
    if not low_risk.empty:
        for repo, group in low_risk.groupby("RepoName"):
            safe_repo = (repo or "not_mapped").replace("/", "_")
            path = os.path.join(low_dir, f"{safe_repo}.md")
            content = _jira_card_bulk_content(group, pr_hint="TBD (Low-risk → bulk PR)")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)


def _jira_card_content(row: pd.Series, pr_hint: str) -> str:
    return (
        "# Jira Card (Placeholder)\n"
        f"Repo: {row.get('RepoName')}\n"
        f"PR: {pr_hint}\n\n"
        "## Vulnerability\n"
        f"- CVE: {row.get('CVE')}\n"
        f"- Package: {row.get('PackageName')}\n"
        f"- Environment: {row.get('Environment')}\n"
        f"- Current: {row.get('CurrentVersion')}\n"
        f"- Recommended: {row.get('RecommendedVersion')}\n"
        f"- Risk: {row.get('RiskLevel')}\n"
        f"- Reason: {row.get('LLMReason')}\n"
        f"- Advisory: {row.get('AdvisoryLink')}\n"
    )


def _jira_card_bulk_content(group: pd.DataFrame, pr_hint: str) -> str:
    repo = group["RepoName"].iloc[0] if not group.empty else "Not Mapped"
    lines = [
        "# Jira Card (Placeholder)",
        f"Repo: {repo}",
        f"PR: {pr_hint}",
        "",
        "## Vulnerabilities (Bulk)",
    ]
    for _, row in group.iterrows():
        lines.append(
            f"- {row.get('CVE')} | {row.get('PackageName')} "
            f"{row.get('CurrentVersion')} → {row.get('RecommendedVersion')} "
            f"({row.get('RiskLevel')})"
        )
    return "\n".join(lines) + "\n"
