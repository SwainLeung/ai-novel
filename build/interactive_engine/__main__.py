"""Small command-line interface for the interactive construction vertical slice."""

from __future__ import annotations

import argparse
import json

from .engine import create_workspace, load_branch_state, record_decision


def main() -> int:
    parser = argparse.ArgumentParser(description="Human-led interactive novel construction slice")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create")
    create.add_argument("workspace_root")
    create.add_argument("workspace_id")
    create.add_argument("--title", required=True)
    create.add_argument("--opening-prompt", required=True)

    decide = commands.add_parser("decide")
    decide.add_argument("workspace")
    decide.add_argument("option_id")
    decide.add_argument("--reviewer", required=True)

    show = commands.add_parser("show")
    show.add_argument("workspace")
    args = parser.parse_args()

    if args.command == "create":
        result = create_workspace(args.workspace_root, args.workspace_id, args.title, args.opening_prompt)
        payload = result["state"]
    elif args.command == "decide":
        payload = record_decision(args.workspace, args.option_id, args.reviewer)
    else:
        payload = load_branch_state(args.workspace)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
