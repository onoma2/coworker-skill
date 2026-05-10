#!/usr/bin/env python3
"""Run multiple coworkers in parallel to vote on a proposal.

This advanced schema:
1. asks N providers to evaluate a task/proposal
2. parses <vote> and <confidence> tags
3. computes a weighted consensus
4. logs the session and updates the consensus ledger
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

# Bootstrap coworker_lib import
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

try:
    from coworker_lib import (
        WAIT_BANNER,
        CoworkSearch,
        build_provider_result,
        find_skill_root,
        format_result_section,
        infer_project_root,
        log_session,
        parse_structured_tags,
        run_with_preview,
        update_consensus,
    )
except ImportError:
    print("[FATAL ERROR: coworker_lib.py not found]", file=sys.stderr)
    sys.exit(1)

VOTE_SYSTEM = (
    "You are a member of a technical review board. Evaluate the provided "
    "proposal/code and provide a clear APPROVE or REJECT verdict. "
    "You MUST include exactly one <vote>APPROVE/REJECT</vote> tag and "
    "one <confidence>0-100</confidence> tag in your response. "
    "Provide a brief, high-signal rationale for your decision."
)

def main() -> int:
    parser = argparse.ArgumentParser(description="Vote on a proposal using multiple coworkers")
    parser.add_argument("--paths", nargs="+", required=True, help="Files to analyze")
    parser.add_argument("--proposal", required=True, help="The proposal or question to vote on")
    parser.add_argument("--decision-id", help="Unique ID for this decision (e.g. d42)")
    parser.add_argument(
        "--providers",
        nargs="+",
        choices=["opencode", "goose", "ollama", "gemini", "codex"],
        default=["opencode", "goose", "ollama", "gemini"],
        help="Which coworker providers to run",
    )
    parser.add_argument("--timeout-sec", type=int, default=180)
    args = parser.parse_args()

    skill_root = find_skill_root()
    task_scripts = skill_root / "coworker-main" / "scripts"
    
    project_root = infer_project_root(args.paths, fallback=os.getcwd())

    # Perform Autonomous Search once for the entire vote
    autonomous_context = ""
    try:
        search = CoworkSearch(project_root)
        autonomous_context = search.get_relevant_context(args.proposal)
    except Exception:
        pass

    # Define commands
    commands = {}
    if "opencode" in args.providers:
        cmd = ["python3", str(task_scripts / "ask-opencode.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["OPENCODE"] = cmd

    if "goose" in args.providers:
        cmd = ["python3", str(task_scripts / "ask-goose.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["GOOSE"] = cmd

    if "ollama" in args.providers:
        cmd = ["python3", str(task_scripts / "ask-ollama.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["OLLAMA"] = cmd

    if "gemini" in args.providers:
        cmd = ["python3", str(task_scripts / "ask-gemini.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["GEMINI"] = cmd

    if "codex" in args.providers:
        cmd = ["python3", str(task_scripts / "ask-codex.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["CODEX"] = cmd

    print_lock = threading.Lock()
    results = {}

    def _worker(name: str, cmd: list[str]) -> tuple[str, object]:
        try:
            rc, out, err, _, _ = run_with_preview(
                cmd, env_bundle=None, timeout_sec=args.timeout_sec, preview_lines=5,
                cwd=os.getcwd(), print_lock=print_lock,
                stdout_preview_label=f"[{name}] ", wait_banner=WAIT_BANNER
            )
            return name, build_provider_result(name.lower(), rc, out, err)
        except subprocess.TimeoutExpired:
            return name, {
                "status": "failure",
                "failure_kind": "timeout",
                "returncode": 124,
                "stdout": "",
                "stderr": f"[TIMEOUT ERROR: {name.lower()} did not return within {args.timeout_sec} seconds.]",
            }

    print(f"=== VOTE: {args.proposal} ===", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=len(commands)) as executor:
        futures = [executor.submit(_worker, name, cmd) for name, cmd in commands.items()]
        for future in futures:
            name, result = future.result()
            results[name] = result

    # Aggregation
    votes = []
    provider_failures = []
    final_transcript = []
    for name, result in results.items():
        if isinstance(result, dict):
            provider_failures.append(
                {
                    "name": name,
                    "failure_kind": result["failure_kind"],
                    "status": result["status"],
                }
            )
            final_transcript.append(
                format_result_section(
                    name,
                    result["returncode"],
                    result["stdout"],
                    result["stderr"],
                    failure_kind=result["failure_kind"],
                )
            )
            continue

        rc = result.returncode
        out = result.stdout
        err = result.stderr
        vote_val = parse_structured_tags(out, "vote")
        conf_val = parse_structured_tags(out, "confidence")

        final_transcript.append(
            format_result_section(
                name,
                rc,
                out,
                err,
                failure_kind=result.failure_kind,
            )
        )

        if not result.ok:
            provider_failures.append(
                {
                    "name": name,
                    "failure_kind": result.failure_kind or "runtime",
                    "status": "failure",
                }
            )
            continue

        try:
            confidence = float(conf_val) if conf_val else 0.0
        except ValueError:
            confidence = 0.0

        votes.append({
            "name": name, 
            "vote": vote_val, 
            "confidence": confidence,
            "elo_score": result.elo_score or 1000
        })

    # Tally with Elo-based weighting
    total_weight = sum(v["elo_score"] for v in votes)
    weighted_approve = sum(v["elo_score"] for v in votes if v["vote"] == "APPROVE")
    weighted_reject = sum(v["elo_score"] for v in votes if v["vote"] == "REJECT")

    avg_conf = sum(v["confidence"] for v in votes) / len(votes) if votes else 0.0
    
    if not votes:
        outcome = "NO CONSENSUS (NO USABLE BALLOTS)"
    elif weighted_approve > weighted_reject:
        outcome = "APPROVED"
    elif weighted_reject > weighted_approve:
        outcome = "REJECTED"
    else:
        outcome = "NO CONSENSUS (TIE)"

    print("\n=== WEIGHTED VOTE TALLY ===")
    for v in votes:
        weight_pct = (v['elo_score'] / total_weight * 100) if total_weight > 0 else 0
        print(f"- {v['name']}: {v['vote']} (Elo: {v['elo_score']}, Influence: {weight_pct:.1f}%)")
    for failure in provider_failures:
        print(f"- {failure['name']}: {failure['failure_kind'].upper()} (status: {failure['status']})")
    
    print(f"\nOUTCOME: {outcome}")
    print(f"AVERAGE CONFIDENCE: {avg_conf:.1f}%")

    # Logging
    session_id = log_session(
        schema="vote",
        transcript="\n\n".join(final_transcript),
        state={
            "proposal": args.proposal,
            "outcome": outcome,
            "avg_confidence": avg_conf,
            "votes": votes,
            "provider_failures": provider_failures,
        }
    )

    # Persistence
    if args.decision_id and outcome != "NO CONSENSUS (TIE)":
        update_consensus(args.decision_id, args.proposal, session_id, avg_conf/100.0)
        print(f"[RECALL] Decision {args.decision_id} persisted to consensus ledger.")

    return 0 if outcome != "REJECTED" else 1

if __name__ == "__main__":
    raise SystemExit(main())
