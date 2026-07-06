from __future__ import annotations

from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends, HTTPException

from db.session import get_db
from db.models import Repository, Vulnerability, RemediationRun

router = APIRouter()


@router.get("/repos/{repo_id}")
def get_repo(repo_id: int, db: Session = Depends(get_db)):
    """Return repository detail with all its vulnerabilities."""
    repo = db.get(Repository, repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    vulns = (
        db.query(Vulnerability)
        .filter(Vulnerability.repo_id == repo_id)
        .order_by(Vulnerability.severity, Vulnerability.package_name)
        .all()
    )

    runs = (
        db.query(RemediationRun)
        .filter(RemediationRun.repo_id == repo_id)
        .order_by(RemediationRun.started_at.desc())
        .limit(5)
        .all()
    )

    return {
        "id": repo.id,
        "name": repo.name,
        "github_url": repo.github_url,
        "account_id": repo.account_id,
        "vulnerabilities": [_vuln_dict(v) for v in vulns],
        "recent_runs": [_run_dict(r) for r in runs],
    }


@router.get("/repos/{repo_id}/vulnerabilities")
def list_repo_vulns(repo_id: int, db: Session = Depends(get_db)):
    """Return paginated vulnerability list for a repo."""
    repo = db.get(Repository, repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    vulns = (
        db.query(Vulnerability)
        .filter(Vulnerability.repo_id == repo_id)
        .order_by(Vulnerability.severity, Vulnerability.package_name)
        .all()
    )
    return [_vuln_dict(v) for v in vulns]


def _vuln_dict(v: Vulnerability) -> dict:
    return {
        "id": v.id,
        "title": v.title,
        "cve_id": v.cve_id,
        "severity": v.severity,
        "status": v.status,
        "cvss_score": v.cvss_score,
        "entity_name": v.entity_name,
        "entity_type": v.entity_type,
        "lambda_function_name": v.lambda_function_name,
        "package_name": v.package_name,
        "installed_version": v.installed_version,
        "fix_versions": v.fix_versions,
        "current_version": v.current_version,
        "recommended_version": v.recommended_version,
        "high_breaking_risk": v.high_breaking_risk,
        "risk_level": v.risk_level,
        "remediation_status": v.remediation_status,
        "pr_url": v.pr_url,
        "jira_key": v.jira_key,
        "description": v.description,
        "detected_at": v.detected_at,
    }


def _run_dict(r: RemediationRun) -> dict:
    return {
        "id": r.id,
        "status": r.status,
        "pr_count": r.pr_count,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "completed_at": r.completed_at.isoformat() if r.completed_at else None,
    }
