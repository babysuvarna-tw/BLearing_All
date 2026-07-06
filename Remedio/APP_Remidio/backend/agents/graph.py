from __future__ import annotations

"""
RemediationAgent – streams each pipeline step as Server-Sent Events.

Current mode: SIMULATION (no external MCP connections required).
When GitHub MCP and Jira MCP are connected in Phase 2, replace the
mock_* helper methods with real MCP tool calls via MultiServerMCPClient.

Event types emitted:
  start       – agent started
  step        – major pipeline step heading
  info        – informational message
  analysis    – JSON: per-package risk analysis result
  pr_created  – JSON: pull request details
  jira        – Jira update status
  complete    – agent finished successfully
  error       – agent failed
"""

import asyncio
import json
from datetime import datetime
from typing import AsyncGenerator, Any

from sqlalchemy.orm import Session

from db.models import Vulnerability, RemediationRun, PullRequest, Repository
from services.risk_calculator import calculate_risk


class RemediationAgent:
    def __init__(self, run_id: int, repo_id: int, db: Session):
        self.run_id = run_id
        self.repo_id = repo_id
        self.db = db

    async def run(self) -> AsyncGenerator[dict[str, Any], None]:
        """Execute the remediation pipeline and yield SSE-compatible events."""
        run = self.db.get(RemediationRun, self.run_id)
        if not run:
            yield self._event("error", "Run record not found")
            return

        run.status = "RUNNING"
        run.started_at = datetime.utcnow()
        self.db.add(run)
        self.db.commit()

        repo = self.db.get(Repository, self.repo_id)
        repo_name = repo.name if repo else f"repo-{self.repo_id}"

        yield self._event("start", f"Remidio agent started for repository: {repo_name}")
        await asyncio.sleep(0.4)

        # ── Step 1: Load vulnerabilities ──────────────────────────────────
        yield self._event("step", "Step 1/5 · Loading vulnerabilities from database")
        await asyncio.sleep(0.3)

        vulns = (
            self.db.query(Vulnerability)
            .filter(
                Vulnerability.repo_id == self.repo_id,
                Vulnerability.remediation_status == "PENDING",
            )
            .all()
        )

        if not vulns:
            yield self._event("info", "No PENDING vulnerabilities found – nothing to remediate.")
            yield self._event("complete", "Agent finished with 0 actions taken.")
            run.status = "COMPLETED"
            run.completed_at = datetime.utcnow()
            self.db.add(run)
            self.db.commit()
            return

        yield self._event("info", f"Found {len(vulns)} pending vulnerabilities across {len({v.package_name for v in vulns})} packages.")
        await asyncio.sleep(0.4)

        # ── Step 2: Fetch package.json from GitHub (simulated) ────────────
        yield self._event("step", "Step 2/5 · Fetching package.json via GitHub MCP (simulated)")
        await asyncio.sleep(0.8)
        yield self._event("info", "GitHub MCP → reading package.json and package-lock.json ...")
        await asyncio.sleep(0.6)
        yield self._event("info", "Note: GitHub MCP will be wired in Phase 2. Using installed_version from Wiz report as current version.")
        await asyncio.sleep(0.3)

        # ── Step 3: Risk analysis ─────────────────────────────────────────
        yield self._event("step", "Step 3/5 · Calculating breaking-risk for each package")
        await asyncio.sleep(0.4)

        analyzed: list[dict] = []

        for vuln in vulns:
            current = vuln.installed_version or "0.0.0"
            recommended = vuln.fix_versions or vuln.installed_version or "0.0.0"

            risk = calculate_risk(
                package_name=vuln.package_name or "",
                current_version=current,
                recommended_version=recommended,
            )

            vuln.current_version = current
            vuln.recommended_version = recommended
            vuln.high_breaking_risk = risk["high_breaking_risk"]
            vuln.risk_level = risk["risk_level"]
            vuln.remediation_status = "ANALYZED"
            self.db.add(vuln)

            record = {
                "id": vuln.id,
                "package": vuln.package_name or "(unknown)",
                "cve": vuln.cve_id or "",
                "current": current,
                "recommended": recommended,
                "risk": risk["risk_level"],
                "reason": risk["reason"],
                "high_breaking_risk": risk["high_breaking_risk"],
            }
            analyzed.append(record)

            yield self._event("analysis", json.dumps(record))
            await asyncio.sleep(0.15)

        self.db.commit()

        high_risk = [a for a in analyzed if a["high_breaking_risk"]]
        low_risk = [a for a in analyzed if not a["high_breaking_risk"]]

        yield self._event(
            "info",
            f"Risk summary → HIGH: {len(high_risk)} package(s), LOW/PATCH: {len(low_risk)} package(s)",
        )
        await asyncio.sleep(0.5)

        # ── Step 4: Create Pull Requests ──────────────────────────────────
        yield self._event("step", "Step 4/5 · Creating Pull Requests via GitHub MCP (simulated)")
        await asyncio.sleep(0.5)

        pr_count = 0

        if high_risk:
            yield self._event(
                "info",
                f"HIGH RISK strategy → 1 isolated PR per package ({len(high_risk)} PRs)",
            )
            for item in high_risk:
                await asyncio.sleep(0.7)
                pkg_slug = (item["package"] or "pkg").replace("/", "-").replace("@", "")
                branch = f"fix/security-{pkg_slug}-{item['recommended']}"
                mock_pr_url = f"https://github.com/org/{repo_name}/pull/{1000 + item['id']}"

                pr = PullRequest(
                    run_id=self.run_id,
                    pr_url=mock_pr_url,
                    branch=branch,
                    risk_type="HIGH",
                    vuln_ids=json.dumps([item["id"]]),
                    status="OPEN",
                )
                self.db.add(pr)

                self.db.query(Vulnerability).filter(Vulnerability.id == item["id"]).update(
                    {"pr_url": mock_pr_url, "remediation_status": "PR_CREATED"}
                )
                pr_count += 1

                yield self._event(
                    "pr_created",
                    json.dumps(
                        {
                            "type": "HIGH",
                            "package": item["package"],
                            "current": item["current"],
                            "recommended": item["recommended"],
                            "branch": branch,
                            "pr_url": mock_pr_url,
                        }
                    ),
                )

            self.db.commit()

        if low_risk:
            await asyncio.sleep(0.7)
            yield self._event(
                "info",
                f"LOW RISK strategy → 1 bulk PR for all {len(low_risk)} safe package(s)",
            )
            await asyncio.sleep(0.8)

            branch = f"fix/security-bulk-{self.run_id}"
            mock_pr_url = f"https://github.com/org/{repo_name}/pull/{2000 + self.run_id}"

            pr = PullRequest(
                run_id=self.run_id,
                pr_url=mock_pr_url,
                branch=branch,
                risk_type="LOW",
                vuln_ids=json.dumps([v["id"] for v in low_risk]),
                status="OPEN",
            )
            self.db.add(pr)

            self.db.query(Vulnerability).filter(
                Vulnerability.id.in_([v["id"] for v in low_risk])
            ).update({"pr_url": mock_pr_url, "remediation_status": "PR_CREATED"}, synchronize_session=False)
            pr_count += 1
            self.db.commit()

            yield self._event(
                "pr_created",
                json.dumps(
                    {
                        "type": "LOW",
                        "packages": [v["package"] for v in low_risk],
                        "branch": branch,
                        "pr_url": mock_pr_url,
                        "count": len(low_risk),
                    }
                ),
            )

        # ── Step 5: Update Jira ───────────────────────────────────────────
        yield self._event("step", "Step 5/5 · Updating Jira cards via Jira MCP (simulated)")
        await asyncio.sleep(0.8)
        yield self._event(
            "jira",
            json.dumps(
                {
                    "status": "pending_integration",
                    "message": "Jira MCP will be connected in Phase 2. Cards will be transitioned to 'In Review' with PR links.",
                }
            ),
        )
        await asyncio.sleep(0.4)

        # ── Finalise ──────────────────────────────────────────────────────
        run.status = "COMPLETED"
        run.completed_at = datetime.utcnow()
        run.pr_count = pr_count
        self.db.add(run)
        self.db.commit()

        yield self._event(
            "complete",
            f"Remediation complete · {pr_count} PR(s) created · {len(high_risk)} high-risk (isolated) · {len(low_risk)} low-risk (bulk)",
        )

    @staticmethod
    def _event(event_type: str, data: str) -> dict[str, Any]:
        return {
            "type": event_type,
            "data": data,
            "timestamp": datetime.utcnow().isoformat(),
        }
