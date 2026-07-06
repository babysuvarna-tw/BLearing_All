from __future__ import annotations

from typing import TypedDict, Optional


class VulnAnalysis(TypedDict):
    id: int
    package: str
    current: str
    recommended: str
    risk: str
    reason: str
    high_breaking_risk: bool


class AgentState(TypedDict):
    run_id: int
    repo_id: int
    repo_name: str
    vulns_total: int
    vulns_analyzed: list[VulnAnalysis]
    high_risk: list[VulnAnalysis]
    low_risk: list[VulnAnalysis]
    prs_created: list[dict]
    jira_updated: bool
    status: str  # RUNNING | COMPLETED | FAILED
    error: Optional[str]
