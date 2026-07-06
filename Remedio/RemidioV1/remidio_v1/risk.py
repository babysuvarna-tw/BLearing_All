from __future__ import annotations

import re
from typing import Optional


CRITICAL_FRAMEWORKS = {
    "react",
    "react-dom",
    "next",
    "express",
    "fastify",
    "koa",
    "nestjs",
    "@nestjs/core",
    "vue",
    "nuxt",
    "@angular/core",
    "angular",
    "webpack",
    "vite",
    "typescript",
    "graphql",
    "prisma",
    "@prisma/client",
}


def _normalize(name: str) -> str:
    return re.sub(r"[-_@/]", "", (name or "").lower())


def parse_version(version: str) -> Optional[tuple[int, int, int]]:
    """
    Extract a loose semver tuple (major, minor, patch) from mixed version strings.
    Examples:
      "6.1.109-118.189.amzn2023" → (6, 1, 109)
      "1.13.2" → (1, 13, 2)
    """
    if not version:
        return None
    nums = re.findall(r"\d+", version)
    if not nums:
        return None
    parts = [int(n) for n in nums[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)  # type: ignore[return-value]


def calculate_risk(
    package_name: str,
    current_version: str,
    recommended_version: str,
) -> tuple[str, bool]:
    """
    Return (risk_level, high_breaking_risk).
    """
    current = parse_version(current_version or "")
    recommended = parse_version(recommended_version or "")

    if not current or not recommended:
        return "UNKNOWN", False

    if recommended == current:
        return "NONE", False

    if recommended[0] > current[0]:
        return "HIGH", True

    if recommended[1] > current[1]:
        norm = _normalize(package_name)
        critical = any(_normalize(name) == norm for name in CRITICAL_FRAMEWORKS)
        return ("HIGH", True) if critical else ("LOW", False)

    return "LOW", False
