"""CLI: Run main pipeline (Wiz → clean/dedup/plan, LLM risk, low/high XLS, Jira cards)."""
from __future__ import annotations

import argparse
import os

from remidio_v1 import config
from remidio_v1.pipeline import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Remidio V1 base pipeline")
    parser.add_argument(
        "--input",
        default=config.WIZ_INPUT,
        help="Path to WizIssues.csv",
    )
    parser.add_argument(
        "--output-dir",
        default=config.OUTPUT_DIR,
        help="Output directory for XLS and Jira placeholders",
    )
    parser.add_argument(
        "--sheet-url",
        default=config.GOOGLE_SHEET_URL,
        help="Google Sheet URL or ID (optional)",
    )
    parser.add_argument(
        "--sheet-tab",
        default=config.GOOGLE_SHEET_TAB,
        help="Worksheet name to read (optional)",
    )
    parser.add_argument(
        "--output-sheet-tab",
        default=config.GOOGLE_SHEET_OUTPUT_TAB,
        help="Worksheet name to write cleaned data",
    )
    parser.add_argument(
        "--service-account",
        default=config.GOOGLE_SERVICE_ACCOUNT_FILE,
        help="Path to Google service account JSON",
    )
    parser.add_argument(
        "--sheet-only",
        action="store_true",
        help="Only create the cleaned sheet and stop",
    )
    parser.add_argument(
        "--prep-only",
        action="store_true",
        help="Create clean/dedup/update plan files and stop before LLM",
    )

    args = parser.parse_args()
    input_path = os.path.abspath(args.input) if args.input else None
    output_dir = os.path.abspath(args.output_dir)

    run_pipeline(
        input_path,
        output_dir,
        sheet_url=(args.sheet_url or None),
        sheet_tab=(args.sheet_tab or None),
        output_sheet_tab=(args.output_sheet_tab or None),
        service_account_file=(args.service_account or None),
        sheet_only=args.sheet_only,
        prep_only=args.prep_only,
    )
    print(f"Done. Outputs written to: {output_dir}")
