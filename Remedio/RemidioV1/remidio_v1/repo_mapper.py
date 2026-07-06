from __future__ import annotations

import os
import re
from typing import Iterable, Optional

import pandas as pd
from packaging.version import InvalidVersion, Version

from remidio_v1.repo_lambda_groups import REPO_LAMBDA_MAP
from remidio_v1.risk import parse_version


CLEAN_COLUMNS = [
    "WizURL",
    "Name",
    "Severity",
    "FirstDetected",
    "LastDetected",
    "Remediation",
    "LocationPath",
    "DetailedName",
    "Version",
    "FixedVersion",
    "DetectionMethod",
    "Projects",
    "AssetID",
    "AssetName",
    "AssetRegion",
    "AssetType",
    "Runtime",
]


def _normalize(value: str) -> str:
    return value.strip().lower()


def _build_repo_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for repo, lambdas in REPO_LAMBDA_MAP.items():
        for lambda_name in lambdas or []:
            key = _normalize(lambda_name)
            if key and key not in lookup:
                lookup[key] = repo
    return lookup


_REPO_BY_LAMBDA = _build_repo_lookup()


def extract_lambda_name(value: str) -> Optional[str]:
    if not value:
        return None

    # ARN format: arn:aws:lambda:region:account:function:func_name
    if "function:" in value:
        return value.split("function:", 1)[1].split(":", 1)[0].strip()

    # URL format: .../functions/<name>?tab=...
    match = re.search(r"/functions/([^/?#]+)", value)
    if match:
        return match.group(1).strip()

    return value.strip()


def map_repo_from_asset_name(asset_name: str) -> Optional[str]:
    if not asset_name:
        return None
    return _REPO_BY_LAMBDA.get(_normalize(asset_name))


def map_repo_from_lambda(lambda_name: str) -> Optional[str]:
    return map_repo_from_asset_name(lambda_name)


def _ensure_columns(df: pd.DataFrame, columns: list[str]) -> None:
    for col in columns:
        if col not in df.columns:
            df[col] = ""


def _first_non_empty(values: Iterable[str]) -> str:
    for value in values:
        text = str(value).strip()
        if text:
            return text
    return ""


def _unique_join(values: Iterable[str]) -> str:
    seen = []
    for value in values:
        text = str(value).strip()
        if text and text not in seen:
            seen.append(text)
    return ", ".join(seen)


def _best_version(values: Iterable[str]) -> str:
    parsed: list[tuple[Version, str]] = []
    fallback: list[tuple[tuple[int, int, int], str]] = []
    for value in values:
        text = str(value).strip()
        if not text:
            continue
        try:
            parsed.append((Version(text), text))
            continue
        except InvalidVersion:
            pass
        parsed_tuple = parse_version(text)
        if parsed_tuple:
            fallback.append((parsed_tuple, text))
    if parsed:
        return max(parsed, key=lambda item: item[0])[1]
    if fallback:
        return max(fallback, key=lambda item: item[0])[1]
    return _first_non_empty(values)


def build_clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    _ensure_columns(df, CLEAN_COLUMNS)
    repo_series = df["AssetName"].apply(map_repo_from_asset_name).fillna("Not Mapped")
    clean_df = df[CLEAN_COLUMNS].copy()
    clean_df["Repo"] = repo_series
    return clean_df


def dedupe_by_repo_cve(
    df: pd.DataFrame,
    *,
    repo_col: str = "Repo",
    cve_col: str = "Name",
) -> pd.DataFrame:
    if repo_col not in df.columns or cve_col not in df.columns:
        return df
    return df.drop_duplicates(subset=[repo_col, cve_col])


def build_repo_update_plan(
    df: pd.DataFrame,
    *,
    repo_col: str = "Repo",
    package_col: str = "DetailedName",
    cve_col: str = "Name",
    current_col: str = "Version",
    fixed_col: str = "FixedVersion",
    asset_type_col: str = "AssetType",
    runtime_col: str = "Runtime",
) -> pd.DataFrame:
    required = {repo_col, package_col, cve_col, current_col, fixed_col}
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"Missing columns for update plan: {missing}")

    grouped = df.groupby([repo_col, package_col], dropna=False)
    plan = grouped.agg(
        CVEList=(cve_col, _unique_join),
        CurrentVersions=(current_col, _unique_join),
        TargetFixedVersion=(fixed_col, _best_version),
        AssetType=(asset_type_col, _first_non_empty) if asset_type_col in df.columns else (cve_col, _first_non_empty),
        Runtime=(runtime_col, _first_non_empty) if runtime_col in df.columns else (cve_col, _first_non_empty),
    )
    plan = plan.reset_index().rename(columns={package_col: "PackageName", repo_col: "Repo"})
    plan["CVECount"] = plan["CVEList"].apply(
        lambda value: len([item for item in value.split(",") if item.strip()]) if value else 0
    )
    return plan


def write_dataframe_files(
    df: pd.DataFrame,
    output_dir: str,
    basename: str,
    *,
    create_csv: bool = True,
    create_xlsx: bool = True,
) -> tuple[str | None, str | None]:
    os.makedirs(output_dir, exist_ok=True)
    csv_path = os.path.join(output_dir, f"{basename}.csv") if create_csv else None
    xlsx_path = os.path.join(output_dir, f"{basename}.xlsx") if create_xlsx else None
    if csv_path:
        df.to_csv(csv_path, index=False)
    if xlsx_path:
        df.to_excel(xlsx_path, index=False)
    return csv_path, xlsx_path
