#!/usr/bin/env python3
"""CLI wrapper for managing git worktrees and staging for coworker tasks."""

import argparse
import os
import pathlib
import sys
import subprocess
import json

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import (
    WorktreeManager,
    StagingArea,
    ConvergenceEngine,
    infer_project_root,
    VerificationTranscript
)

def main():
    parser = argparse.ArgumentParser(description="Coworker Worktree & Staging Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # create
    create_parser = subparsers.add_parser("create", help="Create a new worktree")
    create_parser.add_argument("name", help="Name of the worktree")
    create_parser.add_argument("--branch", help="Branch name")

    # list
    subparsers.add_parser("list", help="List active worktrees")

    # remove
    remove_parser = subparsers.add_parser("remove", help="Remove a worktree")
    remove_parser.add_argument("name", help="Name or path of the worktree")

    # submit
    submit_parser = subparsers.add_parser("submit", help="Submit changes to staging")
    submit_parser.add_argument("--task-id", required=True, help="Task/Session ID")
    submit_parser.add_argument("--provider", required=True, help="Provider name (e.g. goose)")
    submit_parser.add_argument("--patch-file", help="Path to patch file (defaults to git diff)")
    submit_parser.add_argument("--transcript-file", required=True, help="Path to verification transcript")
    submit_parser.add_argument("--files", nargs="+", help="List of files touched")

    # integrate
    integrate_parser = subparsers.add_parser("integrate", help="Integrate staged patches")
    integrate_parser.add_argument("task_id", help="Task/Session ID to integrate")

    args = parser.parse_args()
    project_root = infer_project_root([], fallback=os.getcwd())

    if args.command == "create":
        manager = WorktreeManager(project_root)
        wt_path = manager.create(args.name, args.branch)
        print(f"Created worktree: {wt_path}")

    elif args.command == "list":
        manager = WorktreeManager(project_root)
        wts = manager.list_worktrees()
        if not wts:
            print("No active coworker worktrees.")
        else:
            print("Active Worktrees:")
            for wt in wts:
                print(f"- {wt['name']} ({wt['path']}) branch: {wt.get('branch', 'N/A')}")

    elif args.command == "remove":
        manager = WorktreeManager(project_root)
        manager.remove(args.name)
        print(f"Removed worktree: {args.name}")

    elif args.command == "submit":
        staging = StagingArea(project_root)
        
        patch = ""
        if args.patch_file:
            patch = pathlib.Path(args.patch_file).read_text(encoding="utf-8")
        else:
            # Default to current git diff
            cmd = ["git", "diff", "HEAD"]
            if args.files:
                cmd.extend(["--", *args.files])
            res = subprocess.run(cmd, capture_output=True, text=True)
            patch = res.stdout

        transcript = pathlib.Path(args.transcript_file).read_text(encoding="utf-8")
        
        staging.submit(
            task_id=args.task_id,
            provider=args.provider,
            patch=patch,
            transcript=transcript,
            files_touched=args.files or []
        )
        print(f"Submitted {args.provider} changes for task {args.task_id} to staging.")

    elif args.command == "integrate":
        engine = ConvergenceEngine(project_root)
        results = engine.integrate(args.task_id)
        print(f"Integration results for {args.task_id}:")
        for provider, res in results.items():
            print(f"- {provider}: {res['status']}")
            if "error" in res:
                print(f"  Error: {res['error']}")

if __name__ == "__main__":
    main()
