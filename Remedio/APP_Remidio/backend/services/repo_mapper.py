from __future__ import annotations

import re
import sys
import os
from typing import Optional
from urllib.parse import unquote

# Load REPO_LAMBDA_MAP from the root workspace utility
_root = os.path.join(os.path.dirname(__file__), "..", "..", "..")
sys.path.insert(0, _root)

try:
    from repo_lambda_groups import REPO_LAMBDA_MAP
except ImportError:
    REPO_LAMBDA_MAP: dict = {}

sys.path.pop(0)


def _build_lambda_lookup(mapping: dict) -> dict[str, str]:
    """Invert REPO_LAMBDA_MAP → {lambda_function_name: repo_name}."""
    inverted: dict[str, str] = {}
    for repo_name, lambda_list in mapping.items():
        for fn in lambda_list:
            inverted.setdefault(fn, repo_name)
    return inverted


LAMBDA_LOOKUP: dict[str, str] = _build_lambda_lookup(REPO_LAMBDA_MAP)
ALL_REPOS: list[str] = sorted(REPO_LAMBDA_MAP.keys())


def extract_resource_from_url(url: str) -> tuple[str, str]:
    """
    Parse a CloudProviderURL and return (resource_name, resource_type).
    resource_type is one of: 'lambda', 'ec2', 'unknown', 'invalid'
    """
    if not isinstance(url, str) or not url.strip():
        return "", "invalid"

    try:
        lambda_match = re.search(r"#/functions/([^?&#/]+)", url)
        if lambda_match:
            return unquote(lambda_match.group(1)), "lambda"

        ec2_match = re.search(r"instanceId=([^&#]+)", url)
        if ec2_match:
            return unquote(ec2_match.group(1)), "ec2"
    except re.error:
        return "", "invalid"

    return "", "unknown"


def map_url_to_repo(url: str) -> Optional[str]:
    """Map a CloudProviderURL to a repo name. Returns None if unmapped."""
    resource_name, resource_type = extract_resource_from_url(url)
    if resource_type == "lambda":
        return LAMBDA_LOOKUP.get(resource_name)
    return None


def map_asset_name_to_repo(asset_name: str) -> Optional[str]:
    """
    Fallback: try to match asset name directly against lambda function names
    or repo names when CloudProviderURL is missing.
    """
    if not asset_name:
        return None
    lower = asset_name.lower()
    # Direct lambda function match
    if lower in LAMBDA_LOOKUP:
        return LAMBDA_LOOKUP[lower]
    # Partial match against repo names
    for repo in ALL_REPOS:
        if repo.lower() in lower or lower in repo.lower():
            return repo
    return None
