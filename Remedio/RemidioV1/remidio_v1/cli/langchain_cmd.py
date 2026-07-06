"""CLI: Run LangChain over repo_update_plan.xlsx and optionally trigger CircleCI."""
from __future__ import annotations

import argparse
import json
import os

from remidio_v1 import config
from remidio_v1.langchain_plan import (
    run_repo_update_plan,
    trigger_circleci_pipeline,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run LangChain over repo_update_plan.xlsx"
    )
    parser.add_argument(
        "--input",
        default=config.REPO_UPDATE_PLAN_INPUT,
        help="Path to repo_update_plan.xlsx",
    )
    parser.add_argument(
        "--output",
        default=config.REPO_UPDATE_PLAN_OUTPUT,
        help="Path for LLM-enriched output XLSX",
    )
    parser.add_argument(
        "--cache",
        default=config.REPO_UPDATE_PLAN_CACHE,
        help="Path to LLM cache JSON",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of rows (for testing)",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Disable cache usage",
    )
    parser.add_argument(
        "--trigger-circleci",
        action="store_true",
        help="Trigger CircleCI pipeline after output is written",
    )
    parser.add_argument(
        "--circleci-branch",
        default=os.getenv("CIRCLECI_BRANCH", ""),
        help="CircleCI branch override (optional)",
    )
    parser.add_argument(
        "--circleci-parameters",
        default=os.getenv("CIRCLECI_PARAMETERS", ""),
        help="CircleCI pipeline parameters as JSON string",
    )

    args = parser.parse_args()

    input_path = os.path.abspath(args.input)
    output_path = os.path.abspath(args.output)
    cache_path = os.path.abspath(args.cache)

    output_parent = os.path.dirname(output_path)
    if output_parent:
        os.makedirs(output_parent, exist_ok=True)

    cache_parent = os.path.dirname(cache_path)
    if cache_parent:
        os.makedirs(cache_parent, exist_ok=True)

    run_repo_update_plan(
        input_path=input_path,
        output_path=output_path,
        cache_path=cache_path,
        limit=args.limit,
        use_cache=not args.no_cache,
    )

    if args.trigger_circleci:
        if not config.CIRCLECI_TOKEN or not config.CIRCLECI_PROJECT_SLUG:
            raise RuntimeError("CIRCLECI_TOKEN or CIRCLECI_PROJECT_SLUG is missing.")
        parameters = None
        if args.circleci_parameters:
            parameters = json.loads(args.circleci_parameters)
        trigger_circleci_pipeline(
            token=config.CIRCLECI_TOKEN,
            project_slug=config.CIRCLECI_PROJECT_SLUG,
            branch=args.circleci_branch or None,
            parameters=parameters,
        )

    print(f"Done. Output written to: {output_path}")
