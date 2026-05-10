#!/usr/bin/env python3
"""CLI wrapper for the primary agent to record formal decisions."""

import argparse
import os
import pathlib
import sys

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import update_consensus

def main():
    parser = argparse.ArgumentParser(description="Record a formal decision in the consensus ledger")
    parser.add_argument("--id", required=True, help="Decision ID (e.g., d401)")
    parser.add_argument("--decision", required=True, help="The decision text")
    parser.add_argument("--session", required=True, help="Session ID associated with this decision")
    parser.add_argument("--confidence", type=float, default=1.0, help="Confidence score (0.0 to 1.0)")
    parser.add_argument("--phase", choices=["propose", "commit"], default="commit", help="Commit phase")
    parser.add_argument("--supersedes", nargs="*", help="List of decision IDs this decision supersedes")
    
    args = parser.parse_args()

    update_consensus(
        decision_id=args.id,
        decision=args.decision,
        session_id=args.session,
        confidence=args.confidence,
        supersedes=args.supersedes,
        phase=args.phase
    )
    
    status = "PROPOSED" if args.phase == "propose" else "COMMITTED"
    print(f"[RECALL] Decision {args.id} {status} to consensus ledger.")

if __name__ == "__main__":
    main()
