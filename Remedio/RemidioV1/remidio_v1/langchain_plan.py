from __future__ import annotations

import json
import os
from typing import Any

import httpx
import pandas as pd
from langchain_core.prompts import ChatPromptTemplate
from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from remidio_v1 import config


class Recommendation(BaseModel):
    """Structured response the LLM must return for each row."""
    recommended_version: str = Field(
        ..., description="Version to update to for remediation."
    )
    risk_level: str = Field(
        ..., description="LOW, MEDIUM, or HIGH risk of breaking changes."
    )
    reason: str = Field(..., description="Short explanation for the decision.")


SYSTEM_PROMPT = """
You are a security remediation expert.
Return JSON only using the requested schema.

Rules:
- Use the TargetFixedVersion if it is safe.
- A major version jump is NOT automatically high risk.
- Consider breaking changes for the package and runtime.
- If uncertain, choose MEDIUM and explain why.
""".strip()


HUMAN_PROMPT = """
Repo: {repo}
Package: {package}
CurrentVersions: {current_versions}
TargetFixedVersion: {target_fixed_version}
CVEList: {cve_list}
Runtime: {runtime}
AssetType: {asset_type}
""".strip()


def _load_cache(path: str) -> dict[str, dict[str, str]]:
    """Load JSON cache; return empty dict on missing/invalid file."""
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}


def _save_cache(path: str, cache: dict[str, dict[str, str]]) -> None:
    """Persist cache to disk (pretty-printed for readability)."""
    if not path:
        return
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(cache, handle, indent=2, sort_keys=True)


def _cache_key(row: pd.Series) -> str:
    """Create a stable cache key using the fields that affect output."""
    parts = [
        str(row.get("Repo", "")).strip(),
        str(row.get("PackageName", "")).strip(),
        str(row.get("CurrentVersions", "")).strip(),
        str(row.get("TargetFixedVersion", "")).strip(),
        str(row.get("CVEList", "")).strip(),
        str(row.get("Runtime", "")).strip(),
        str(row.get("AssetType", "")).strip(),
    ]
    return "|".join(parts)


def _build_chain() -> Any:
    """Build LangChain prompt + model with structured output."""
    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY is missing. Set it in .env.")
    if "haiku" not in (config.ANTHROPIC_MODEL or "").lower():
        raise RuntimeError("ANTHROPIC_MODEL must be a Haiku model.")
    # Prompt asks for a structured JSON response that matches Recommendation.
    prompt = ChatPromptTemplate.from_messages(
        [("system", SYSTEM_PROMPT), ("human", HUMAN_PROMPT)]
    )
    # Low temperature for deterministic, risk-focused recommendations.
    model = ChatAnthropic(
        anthropic_api_key=config.ANTHROPIC_API_KEY,
        model=config.ANTHROPIC_MODEL,
        temperature=0.2,
    )
    return prompt | model.with_structured_output(Recommendation)


def run_repo_update_plan(
    input_path: str,
    output_path: str,
    *,
    cache_path: str = "",
    limit: int | None = None,
    use_cache: bool = True,
) -> pd.DataFrame:
    """
    Read repo_update_plan.xlsx, call the LLM per row, and write enriched XLSX.
    """
    # Input is produced by the main pipeline; keep all values as strings.
    df = pd.read_excel(input_path, dtype=str).fillna("")
    if limit:
        df = df.head(limit)

    chain = _build_chain()
    cache = _load_cache(cache_path) if use_cache else {}

    results: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        # Build the LLM payload from the spreadsheet row.
        payload = {
            "repo": row.get("Repo", ""),
            "package": row.get("PackageName", ""),
            "current_versions": row.get("CurrentVersions", ""),
            "target_fixed_version": row.get("TargetFixedVersion", ""),
            "cve_list": row.get("CVEList", ""),
            "runtime": row.get("Runtime", ""),
            "asset_type": row.get("AssetType", ""),
        }

        key = _cache_key(row)
        if use_cache and key in cache:
            rec = cache[key]
        else:
            if not payload["target_fixed_version"]:
                # Without a fixed version we skip LLM and mark unknown.
                rec = {
                    "recommended_version": payload["current_versions"],
                    "risk_level": "UNKNOWN",
                    "reason": "TargetFixedVersion missing; no LLM call.",
                }
            else:
                # Call the LLM and parse the structured output.
                result: Recommendation = chain.invoke(payload)
                rec = result.model_dump()
            if use_cache:
                cache[key] = rec

        combined = {**row.to_dict(), **rec}
        results.append(combined)

    if use_cache:
        _save_cache(cache_path, cache)

    # Write enriched output with recommended version + risk level.
    output_df = pd.DataFrame(results)
    output_df.to_excel(output_path, index=False)
    return output_df


def trigger_circleci_pipeline(
    *,
    token: str,
    project_slug: str,
    branch: str | None = None,
    parameters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Trigger CircleCI pipeline after plan generation (optional CLI flag)."""
    url = f"https://circleci.com/api/v2/project/{project_slug}/pipeline"
    headers = {"Circle-Token": token}
    payload: dict[str, Any] = {}
    if branch:
        payload["branch"] = branch
    if parameters:
        payload["parameters"] = parameters

    response = httpx.post(url, json=payload, headers=headers, timeout=20)
    response.raise_for_status()
    return response.json()
