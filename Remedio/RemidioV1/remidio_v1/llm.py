from __future__ import annotations

import json
from typing import Optional

from anthropic import Anthropic

from remidio_v1 import config


class LLMClient:
    def __init__(self, api_key: str, model: str) -> None:
        # Thin wrapper around Anthropic client for consistent prompts/parsing.
        self.client = Anthropic(api_key=api_key)
        self.model = model

    def recommend_version(
        self,
        *,
        cve: str,
        package_name: str,
        current_version: str,
        fixed_version: str,
        advisory_url: str,
        environment: str,
    ) -> tuple[str, str, str]:
        """
        Ask LLM for recommended version, risk level, and a short reason.
        Returns (recommended_version, reason, risk_level).
        """
        # Prompt is designed to force a small JSON schema response.
        prompt = f"""
You are a security remediation expert.

Return JSON only with the keys:
- recommended_version
- risk_level
- reason

Context:
CVE: {cve}
Package: {package_name}
Environment: {environment}
CurrentVersion: {current_version}
WizFixedVersion: {fixed_version}
Advisory: {advisory_url}

Requirements:
- recommended_version must be a concrete version string.
- Use WizFixedVersion if it is clear and safe.
- If uncertain, still choose the safest fixed version.
- risk_level must be one of LOW, MEDIUM, HIGH, UNKNOWN.
- risk_level should reflect the likelihood of breaking changes for this update.
""".strip()

        # Low temperature for stability across runs.
        response = self.client.messages.create(
            model=self.model,
            max_tokens=600,
            temperature=0.2,
            messages=[{"role": "user", "content": prompt}],
        )

        # Concatenate the text blocks into a single response string.
        raw = ""
        for block in response.content or []:
            if hasattr(block, "text"):
                raw += block.text or ""
            elif isinstance(block, dict) and block.get("type") == "text":
                raw += block.get("text", "")
        raw = raw.strip()
        try:
            data = json.loads(raw)
            recommended = data.get("recommended_version", "")
            reason = data.get("reason", "")
            risk_level = data.get("risk_level", "")
            return recommended, reason, risk_level
        except json.JSONDecodeError:
            # Fallback: pick the first non-empty line as a version hint.
            lines = [line.strip() for line in raw.splitlines() if line.strip()]
            recommended = lines[0] if lines else ""
            return recommended, "LLM response not JSON; parsed best-effort.", "UNKNOWN"


def build_llm_client() -> LLMClient:
    """Validate config and return a ready-to-use LLM client."""
    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY is missing. Set it in .env.")
    if "haiku" not in (config.ANTHROPIC_MODEL or "").lower():
        raise RuntimeError("ANTHROPIC_MODEL must be a Haiku model.")
    return LLMClient(api_key=config.ANTHROPIC_API_KEY, model=config.ANTHROPIC_MODEL)
