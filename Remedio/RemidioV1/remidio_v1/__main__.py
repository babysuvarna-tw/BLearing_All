"""
Remidio V1 – single entry point. Run from project root (RemidioV1):

  python -m remidio_v1 pipeline [options]
  python -m remidio_v1 langchain-plan [options]
  python -m remidio_v1 remediation [options]
  python -m remidio_v1 post-merge [options]

All default paths live under the remidio_v1 package directory.
"""
from __future__ import annotations

import argparse
import sys


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="remidio_v1",
        description="Remidio V1 – security remediation pipeline and automation",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("pipeline", help="Run main pipeline (Wiz → clean/dedup/plan, LLM risk, low/high XLS)")
    subparsers.add_parser("langchain-plan", help="Run LangChain over repo_update_plan.xlsx")
    subparsers.add_parser("remediation", help="Apply dependency updates and open PRs")
    subparsers.add_parser("post-merge", help="Trigger CircleCI after PRs are merged")

    args, rest = parser.parse_known_args()
    sys.argv = [sys.argv[0]] + rest

    if args.command == "pipeline":
        from remidio_v1.cli.pipeline_cmd import main as run
        run()
    elif args.command == "langchain-plan":
        from remidio_v1.cli.langchain_cmd import main as run
        run()
    elif args.command == "remediation":
        from remidio_v1.cli.remediation_cmd import main as run
        run()
    elif args.command == "post-merge":
        from remidio_v1.cli.post_merge_cmd import main as run
        run()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
