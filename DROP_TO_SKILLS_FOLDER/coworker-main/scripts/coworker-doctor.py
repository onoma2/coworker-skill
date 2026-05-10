#!/usr/bin/env python3
"""Coworker Doctor: High-rigor integrity checks for the technical memory vault."""

import argparse
import os
import pathlib
import sys
import json

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import infer_project_root
from ledger_checker import LedgerIntegrityChecker
from index_checker import IndexConsistencyChecker

def main():
    parser = argparse.ArgumentParser(description="Audit coworker vault integrity")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    args = parser.parse_args()

    project_root = infer_project_root([], fallback=os.getcwd())
    
    results = {
        "ledger": LedgerIntegrityChecker().check(project_root),
        "index": IndexConsistencyChecker().check(project_root)
    }

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print("=== COWORKER DOCTOR REPORT ===")
        
        # Ledger
        print("\n[Ledger Integrity]")
        if results["ledger"]["status"] == "ok":
            print("  ✅ All supersedes IDs are valid.")
        else:
            print(f"  ❌ Missing IDs found: {len(results['ledger']['missing_ids'])}")
            for m in results["ledger"]["missing_ids"]:
                print(f"    - {m['missing_id']} (referenced by {m['referenced_by']})")
                
        # Index
        print("\n[Index Consistency]")
        if not results["index"]["orphaned_files"]:
            print("  ✅ All session notes are indexed.")
        else:
            print(f"  ❌ Orphaned session files found: {len(results['index']['orphaned_files'])}")
            for f in results["index"]["orphaned_files"]:
                print(f"    - {f}")
        
        print("\nAudit complete.")

if __name__ == "__main__":
    main()
