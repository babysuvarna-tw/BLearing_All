from __future__ import annotations

import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from db.session import get_db
from db.models import RemediationRun, Repository
from agents.graph import RemediationAgent

router = APIRouter()


@router.post("/remediation/run/{repo_id}")
def start_remediation_run(repo_id: int, db: Session = Depends(get_db)):
    """
    Create a new remediation run record and return its ID.
    The UI then connects to the SSE stream endpoint to receive live events.
    """
    repo = db.get(Repository, repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    run = RemediationRun(
        repo_id=repo_id,
        status="PENDING",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return {"run_id": run.id, "repo_id": repo_id, "status": run.status}


@router.get("/remediation/stream/{run_id}")
async def stream_remediation(run_id: int, db: Session = Depends(get_db)):
    """
    SSE endpoint – streams real-time agent events for a given run.
    The frontend connects here with EventSource to display live progress.
    """
    run = db.get(RemediationRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    async def event_generator():
        agent = RemediationAgent(run_id=run_id, repo_id=run.repo_id, db=db)
        async for event in agent.run():
            yield {
                "event": event["type"],
                "data": json.dumps(event),
            }
            await asyncio.sleep(0)  # yield control to event loop

    return EventSourceResponse(event_generator())


@router.get("/remediation/runs/{repo_id}")
def list_runs(repo_id: int, db: Session = Depends(get_db)):
    """Return all remediation runs for a repository."""
    runs = (
        db.query(RemediationRun)
        .filter(RemediationRun.repo_id == repo_id)
        .order_by(RemediationRun.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "status": r.status,
            "pr_count": r.pr_count,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "error_message": r.error_message,
        }
        for r in runs
    ]


@router.get("/remediation/run/{run_id}/prs")
def list_run_prs(run_id: int, db: Session = Depends(get_db)):
    """Return pull requests created in a given run."""
    run = db.get(RemediationRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return [
        {
            "id": pr.id,
            "pr_url": pr.pr_url,
            "branch": pr.branch,
            "risk_type": pr.risk_type,
            "status": pr.status,
            "vuln_ids": json.loads(pr.vuln_ids) if pr.vuln_ids else [],
            "created_at": pr.created_at.isoformat(),
        }
        for pr in run.pull_requests
    ]
