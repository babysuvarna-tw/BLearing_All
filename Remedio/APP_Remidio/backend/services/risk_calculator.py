from __future__ import annotations

from typing import Optional

try:
    from packaging.version import Version, InvalidVersion
except ImportError:
    Version = None  # type: ignore
    InvalidVersion = Exception  # type: ignore

# Packages where a minor version bump still carries HIGH breaking risk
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
    "babel",
    "typescript",
    "graphql",
    "prisma",
    "@prisma/client",
}


def _normalize(name: str) -> str:
    return name.lower().replace("-", "").replace("_", "").replace("@", "").replace("/", "")


def calculate_risk(
    package_name: str,
    current_version: str,
    recommended_version: str,
    is_dev_dependency: bool = False,
) -> dict:
    """
    Determine High Breaking Risk for a version bump.

    Returns:
        {
          "high_breaking_risk": bool,
          "risk_level": "HIGH" | "LOW" | "PATCH" | "NONE" | "UNKNOWN",
          "reason": str,
        }
    """
    if is_dev_dependency:
        return {
            "high_breaking_risk": False,
            "risk_level": "LOW",
            "reason": "devDependency – safe to update automatically",
        }

    if not current_version or not recommended_version:
        return {
            "high_breaking_risk": False,
            "risk_level": "UNKNOWN",
            "reason": "version information unavailable",
        }

    if Version is None:
        return {
            "high_breaking_risk": False,
            "risk_level": "UNKNOWN",
            "reason": "packaging library not installed",
        }

    try:
        curr = Version(current_version.lstrip("^~>=<v"))
        rec = Version(recommended_version.lstrip("^~>=<v"))
    except InvalidVersion:
        return {
            "high_breaking_risk": False,
            "risk_level": "UNKNOWN",
            "reason": f"cannot parse versions: {current_version!r} → {recommended_version!r}",
        }

    if rec <= curr:
        return {
            "high_breaking_risk": False,
            "risk_level": "NONE",
            "reason": "already at or above recommended version",
        }

    # Major bump → always HIGH
    if rec.major > curr.major:
        return {
            "high_breaking_risk": True,
            "risk_level": "HIGH",
            "reason": f"major version bump ({curr.major}.x → {rec.major}.x)",
        }

    # Minor bump on critical framework → HIGH
    if rec.minor > curr.minor:
        pkg_norm = _normalize(package_name)
        is_critical = any(_normalize(f) == pkg_norm for f in CRITICAL_FRAMEWORKS)
        if is_critical:
            return {
                "high_breaking_risk": True,
                "risk_level": "HIGH",
                "reason": f"minor bump on critical framework {package_name}",
            }
        return {
            "high_breaking_risk": False,
            "risk_level": "LOW",
            "reason": "minor bump on non-critical utility",
        }

    # Patch bump → always LOW
    return {
        "high_breaking_risk": False,
        "risk_level": "PATCH",
        "reason": f"patch-only bump ({curr} → {rec})",
    }


def batch_calculate_risk(
    vulns: list[dict],
) -> list[dict]:
    """
    Process a list of vulnerability dicts (with package_name, installed_version, fix_versions)
    and return them enriched with risk fields.
    """
    results = []
    for v in vulns:
        risk = calculate_risk(
            package_name=v.get("package_name") or "",
            current_version=v.get("installed_version") or "",
            recommended_version=v.get("fix_versions") or "",
        )
        results.append({**v, **risk})
    return results
