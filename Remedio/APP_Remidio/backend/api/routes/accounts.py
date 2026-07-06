from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends, HTTPException

from db.session import get_db
from db.models import Account, Repository, Vulnerability

router = APIRouter()


def _severity_counts(vulns: list[Vulnerability]) -> dict[str, int]:
    counts: dict[str, int] = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "UNKNOWN": 0}
    for v in vulns:
        sev = (v.severity or "UNKNOWN").upper()
        counts[sev] = counts.get(sev, 0) + 1
    return counts


@router.get("/accounts")
def list_accounts(db: Session = Depends(get_db)):
    """
    Return all accounts with aggregated vulnerability counts and repo counts.
    This drives the top-level dashboard.
    """
    accounts = db.query(Account).order_by(Account.account_name).all()
    result = []
    for acc in accounts:
        vulns = acc.vulnerabilities
        severity_counts = _severity_counts(vulns)
        result.append(
            {
                "id": acc.id,
                "account_id": acc.account_id,
                "account_name": acc.account_name,
                "cloud_provider": acc.cloud_provider,
                "repo_count": len(acc.repositories),
                "total_vulns": len(vulns),
                "severity_counts": severity_counts,
            }
        )
    return result


@router.get("/accounts/{account_id}")
def get_account(account_id: int, db: Session = Depends(get_db)):
    """Return a single account with its repos and vulnerability summaries."""
    acc = db.get(Account, account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Account not found")

    repos_data = []
    for repo in acc.repositories:
        vulns = repo.vulnerabilities
        severity_counts = _severity_counts(vulns)
        pending = sum(1 for v in vulns if v.remediation_status == "PENDING")
        pr_created = sum(1 for v in vulns if v.remediation_status == "PR_CREATED")
        repos_data.append(
            {
                "id": repo.id,
                "name": repo.name,
                "github_url": repo.github_url,
                "total_vulns": len(vulns),
                "pending_vulns": pending,
                "pr_created_vulns": pr_created,
                "severity_counts": severity_counts,
            }
        )

    return {
        "id": acc.id,
        "account_id": acc.account_id,
        "account_name": acc.account_name,
        "cloud_provider": acc.cloud_provider,
        "repos": repos_data,
    }
