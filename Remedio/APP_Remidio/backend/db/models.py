from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import ForeignKey, String, Float, Boolean, Integer, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.session import Base


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(512))
    original_filename: Mapped[str] = mapped_column(String(512))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    mapped_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="processing")

    accounts: Mapped[list[Account]] = relationship("Account", back_populates="report", cascade="all, delete-orphan")


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(128), index=True)
    account_name: Mapped[str] = mapped_column(String(256))
    cloud_provider: Mapped[str] = mapped_column(String(32), default="AWS")
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id"))

    report: Mapped[Report] = relationship("Report", back_populates="accounts")
    repositories: Mapped[list[Repository]] = relationship("Repository", back_populates="account", cascade="all, delete-orphan")
    vulnerabilities: Mapped[list[Vulnerability]] = relationship("Vulnerability", back_populates="account")


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(256), index=True)
    github_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))

    account: Mapped[Account] = relationship("Account", back_populates="repositories")
    vulnerabilities: Mapped[list[Vulnerability]] = relationship("Vulnerability", back_populates="repository")
    remediation_runs: Mapped[list[RemediationRun]] = relationship("RemediationRun", back_populates="repository", cascade="all, delete-orphan")


class Vulnerability(Base):
    __tablename__ = "vulnerabilities"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id"))
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    repo_id: Mapped[Optional[int]] = mapped_column(ForeignKey("repositories.id"), nullable=True)

    # --- From Wiz report ---
    title: Mapped[str] = mapped_column(String(512), default="")
    cve_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    severity: Mapped[str] = mapped_column(String(32), default="UNKNOWN")
    status: Mapped[str] = mapped_column(String(64), default="OPEN")
    cvss_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    entity_name: Mapped[str] = mapped_column(String(256), default="")
    entity_type: Mapped[str] = mapped_column(String(64), default="")
    cloud_provider_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lambda_function_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    package_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    installed_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    fix_versions: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    detected_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # --- Added by agent ---
    current_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    recommended_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    high_breaking_risk: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    risk_level: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    # --- Remediation ---
    remediation_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    pr_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    jira_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    account: Mapped[Account] = relationship("Account", back_populates="vulnerabilities")
    repository: Mapped[Optional[Repository]] = relationship("Repository", back_populates="vulnerabilities")


class RemediationRun(Base):
    __tablename__ = "remediation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    repo_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"))
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    agent_log: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pr_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    repository: Mapped[Repository] = relationship("Repository", back_populates="remediation_runs")
    pull_requests: Mapped[list[PullRequest]] = relationship("PullRequest", back_populates="run", cascade="all, delete-orphan")


class PullRequest(Base):
    __tablename__ = "pull_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("remediation_runs.id"))
    pr_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    branch: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    risk_type: Mapped[str] = mapped_column(String(16), default="LOW")
    status: Mapped[str] = mapped_column(String(32), default="OPEN")
    vuln_ids: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    run: Mapped[RemediationRun] = relationship("RemediationRun", back_populates="pull_requests")
