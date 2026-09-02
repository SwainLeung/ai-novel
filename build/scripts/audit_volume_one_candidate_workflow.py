#!/usr/bin/env python3
"""Read-only integrity audit for the project-v2 volume-one candidate workflow."""

from __future__ import annotations

import argparse
import json

from generate_volume_one_candidate_drafts import audit_volume_one_candidate_workflow


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Readiness → outline → draft links for volume 1 candidates")
    parser.add_argument("--project-id", required=True)
    args = parser.parse_args()
    result = audit_volume_one_candidate_workflow(args.project_id)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
