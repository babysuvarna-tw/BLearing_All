from __future__ import annotations

import os
import uuid
from datetime import datetime
from typing import Optional

import pandas as pd
from sqlalchemy.orm import Session

from db.models import Report, Account, Repository, Vulnerability
from services.repo_mapper import map_url_to_repo, map_asset_name_to_repo
from config import settings

# ---------------------------------------------------------------------------
# Column name normalisation
# Maps canonical field names to the various column headers Wiz exports use.
# ---------------------------------------------------------------------------
COLUMN_ALIASES: dict[str, list[str]] = {
    "title": ["name", "title", "issue name", "vulnerability name", "issue title", "finding name"],
    "severity": ["severity"],
    "status": ["status"],
    "cve_id": ["cves", "cve", "cve id", "cve-id", "cve_id"],
    "cvss_score": ["cvss score", "cvss", "cvss_score", "cvss score (nvd)"],
    "entity_name": ["entity name", "asset name", "entityname", "resource name", "resource id"],
    "entity_type": ["entity type", "asset type", "entitytype", "resource type", "type"],
    "cloud_platform": ["cloud platform", "cloud provider", "provider", "cloud"],
    "account_name": [
        "subscription name",
        "account name",
        "subscription_name",
        "aws account name",
        "project name",
    ],
    "account_id": [
        "subscription external id",
        "account id",
        "subscription id",
        "aws account id",
        "project id",
        "subscription external id (cloud provider id)",
    ],
    "cloud_provider_url": [
        "cloudproviderurl",
        "cloud provider url",
        "resource url",
        "url",
        "cloud provider id",
    ],
    "package_name": ["package name", "package_name", "packagename", "library name"],
    "installed_version": [
        "package version",
        "installed version",
        "version",
        "current version",
        "installed version (normalized)",
    ],
    "fix_versions": [
        "fix versions",
        "fixed version",
        "fix version",
        "recommended version",
        "patched versions",
    ],
    "description": ["description", "details", "summary"],
    "detected_at": ["detected at", "detected_at", "created at", "created_at", "first seen at"],
}


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename DataFrame columns to canonical names using COLUMN_ALIASES."""
    lower_map = {col.lower().strip(): col for col in df.columns}
    rename: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        if canonical in df.columns:
            continue  # already correctly named
        for alias in aliases:
            if alias in lower_map and lower_map[alias] not in rename.values():
                rename[lower_map[alias]] = canonical
                break
    return df.rename(columns=rename)


def _safe_str(val) -> Optional[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    return str(val).strip() or None


def _safe_float(val) -> Optional[float]:
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def read_file(filepath: str) -> pd.DataFrame:
    """Read CSV or Excel file into a DataFrame."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext in (".xls", ".xlsx"):
        return pd.read_excel(filepath, dtype=str)
    return pd.read_csv(filepath, dtype=str, encoding="utf-8", on_bad_lines="skip")


def ingest_report(filepath: str, original_filename: str, db: Session) -> Report:
    """
    Parse a vulnerability report file, map assets to repos, and persist to DB.
    Returns the created Report record.
    """
    df = read_file(filepath)
    df = _normalize_columns(df)
    df = df.where(pd.notnull(df), None)

    report = Report(
        filename=os.path.basename(filepath),
        original_filename=original_filename,
        row_count=len(df),
        status="processing",
    )
    db.add(report)
    db.flush()  # get report.id

    # Cache: (account_id_str, cloud_provider) → Account ORM object
    account_cache: dict[str, Account] = {}
    # Cache: (account.id, repo_name) → Repository ORM object
    repo_cache: dict[tuple[int, str], Repository] = {}

    mapped_count = 0

    for _, row in df.iterrows():
        account_id_str = _safe_str(row.get("account_id")) or "unknown"
        account_name = _safe_str(row.get("account_name")) or account_id_str
        cloud_platform = (_safe_str(row.get("cloud_platform")) or "AWS").upper()

        cache_key = f"{account_id_str}|{cloud_platform}"
        if cache_key not in account_cache:
            account = Account(
                account_id=account_id_str,
                account_name=account_name,
                cloud_provider=cloud_platform,
                report_id=report.id,
            )
            db.add(account)
            db.flush()
            account_cache[cache_key] = account
        account = account_cache[cache_key]

        # --- Map asset → repo ---
        cloud_url = _safe_str(row.get("cloud_provider_url"))
        entity_name = _safe_str(row.get("entity_name")) or ""

        repo_name: Optional[str] = None
        lambda_fn: Optional[str] = None

        if cloud_url:
            repo_name = map_url_to_repo(cloud_url)
            if repo_name:
                # Extract lambda function name from URL for display
                import re, urllib.parse
                m = re.search(r"#/functions/([^?&#/]+)", cloud_url)
                if m:
                    lambda_fn = urllib.parse.unquote(m.group(1))

        if not repo_name and entity_name:
            repo_name = map_asset_name_to_repo(entity_name)

        repo: Optional[Repository] = None
        if repo_name:
            repo_key = (account.id, repo_name)
            if repo_key not in repo_cache:
                repository = Repository(name=repo_name, account_id=account.id)
                db.add(repository)
                db.flush()
                repo_cache[repo_key] = repository
            repo = repo_cache[repo_key]
            mapped_count += 1

        vuln = Vulnerability(
            report_id=report.id,
            account_id=account.id,
            repo_id=repo.id if repo else None,
            title=_safe_str(row.get("title")) or "Unknown Vulnerability",
            cve_id=_safe_str(row.get("cve_id")),
            severity=(_safe_str(row.get("severity")) or "UNKNOWN").upper(),
            status=_safe_str(row.get("status")) or "OPEN",
            cvss_score=_safe_float(row.get("cvss_score")),
            entity_name=entity_name,
            entity_type=_safe_str(row.get("entity_type")) or "",
            cloud_provider_url=cloud_url,
            lambda_function_name=lambda_fn or entity_name,
            package_name=_safe_str(row.get("package_name")),
            installed_version=_safe_str(row.get("installed_version")),
            fix_versions=_safe_str(row.get("fix_versions")),
            description=_safe_str(row.get("description")),
            detected_at=_safe_str(row.get("detected_at")),
        )
        db.add(vuln)

    report.mapped_count = mapped_count
    report.status = "done"
    db.commit()
    db.refresh(report)
    return report
