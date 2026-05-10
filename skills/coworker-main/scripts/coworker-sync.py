#!/usr/bin/env python3
"""
Multi-Repo Consensus Synchronization tool.
Pulls decisions from a sibling repository and merges them using the ConsensusMerger.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import (
    ConsensusMerger,
    ensure_cowork_init,
    fetch_remote_ledger,
    find_project_root,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Synchronize consensus with sibling repositories.")
    parser.add_argument("--from", dest="source_repo", required=True, help="Path or Git URL of the sibling repository")
    args = parser.parse_args(argv)

    try:
        local_root = ensure_cowork_init()
        source_input = args.source_repo
        
        is_remote = "://" in source_input or ":" in source_input
        
        if is_remote:
            print(f"=== SYNC: {local_root.name} <--- [REMOTE] {source_input} ===", file=sys.stderr)
            source_ledger = fetch_remote_ledger(source_input)
        else:
            source_root = pathlib.Path(source_input).resolve()
            if not source_root.exists():
                print(f"[ERROR: Source repository not found at {source_root}]", file=sys.stderr)
                return 1
            source_ledger = source_root / ".cowork" / "consensus.jsonl"
            if not source_ledger.exists():
                print(f"[ERROR: Source does not contain a coworker vault at {source_ledger}]", file=sys.stderr)
                return 1
            print(f"=== SYNC: {local_root.name} <--- [LOCAL] {source_root.name} ===", file=sys.stderr)

        merger = ConsensusMerger(local_root)
        stats = merger.merge_foreign_ledger(source_ledger)
        
        if "error" in stats:
            print(f"[ERROR: {stats['error']}]", file=sys.stderr)
            return 1
            
        print(f"Imported:   {stats['imported']}")
        print(f"Skipped:    {stats['skipped']} (already present)")
        
        if stats["conflicts"] > 0:
            print(f"\x1b[33mConflicts:  {stats['conflicts']} (Split-brain forks detected!)\x1b[0m")
            print("Check .cowork/consensus/Index.md to visualize divergent terminal nodes.", file=sys.stderr)
            
        if stats["quarantined"] > 0:
            print(f"\x1b[31mQuarantined: {stats['quarantined']} (Unproven causal lineage!)\x1b[0m")
            print("These entries require missing parent decisions from other sibling nodes.", file=sys.stderr)

        if stats["imported"] > 0:
            print("\nConsensus synchronized successfully.", file=sys.stderr)
        else:
            print("\nNo new decisions found in sibling.", file=sys.stderr)

    except Exception as exc:
        print(f"[FATAL ERROR: {exc}]", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
