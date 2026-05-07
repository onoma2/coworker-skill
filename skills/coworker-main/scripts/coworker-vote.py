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
        find_skill_root,
        format_result_section,
        get_consensus_summary,
        get_coworker_guidelines,
        get_recent_history,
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
        choices=["opencode", "goose", "ollama", "gemini"],
        default=["opencode", "goose", "ollama", "gemini"],
        help="Which coworker providers to run",
    )
    parser.add_argument("--timeout-sec", type=int, default=180)
    args = parser.parse_args()

    skill_root = find_skill_root()
    task_scripts = skill_root / "coworker-main" / "scripts"
    
    guidelines = get_coworker_guidelines()
    memory = get_consensus_summary() + get_recent_history()
    prompt = f"{guidelines}{memory}Proposal: {args.proposal}\n"

    # Define commands
    commands = {}
    if "opencode" in args.providers:
        commands["OPENCODE"] = ["python3", str(task_scripts / "ask-opencode.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
    if "goose" in args.providers:
        commands["GOOSE"] = ["python3", str(task_scripts / "ask-goose.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
    if "ollama" in args.providers:
        commands["OLLAMA"] = ["python3", str(task_scripts / "ask-ollama.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
    if "gemini" in args.providers:
        commands["GEMINI"] = ["python3", str(task_scripts / "ask-gemini.py"), "--paths", *args.paths, "--question", args.proposal, "--system", VOTE_SYSTEM, "--timeout-sec", str(args.timeout_sec)]

    print_lock = threading.Lock()
    results = {}

    def _worker(name: str, cmd: list[str]) -> tuple[str, int, str, str]:
        rc, out, err, _, _ = run_with_preview(
            cmd, env_bundle=None, timeout_sec=args.timeout_sec, preview_lines=5,
            cwd=os.getcwd(), print_lock=print_lock,
            stdout_preview_label=f"[{name}] ", wait_banner=WAIT_BANNER
        )
        return name, rc, out, err

    print(f"=== VOTE: {args.proposal} ===", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=len(commands)) as executor:
        futures = [executor.submit(_worker, name, cmd) for name, cmd in commands.items()]
        for future in futures:
            name, rc, out, err = future.result()
            results[name] = (rc, out, err)

    # Aggregation
    votes = []
    final_transcript = []
    for name, (rc, out, err) in results.items():
        vote_val = parse_structured_tags(out, "vote")
        conf_val = parse_structured_tags(out, "confidence")
        
        try:
            confidence = float(conf_val) if conf_val else 0.0
        except ValueError:
            confidence = 0.0
            
        votes.append({"name": name, "vote": vote_val, "confidence": confidence})
        final_transcript.append(format_result_section(name, rc, out, err))

    # Tally
    approves = [v for v in votes if v["vote"] == "APPROVE"]
    rejects = [v for v in votes if v["vote"] == "REJECT"]
    
    avg_conf = sum(v["confidence"] for v in votes) / len(votes) if votes else 0.0
    outcome = "APPROVED" if len(approves) > len(rejects) else "REJECTED"
    if len(approves) == len(rejects): outcome = "NO CONSENSUS (TIE)"

    print("\n=== VOTE TALLY ===")
    for v in votes:
        print(f"- {v['name']}: {v['vote']} (Confidence: {v['confidence']})")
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
            "votes": votes
        }
    )

    # Persistence
    if args.decision_id and outcome != "NO CONSENSUS (TIE)":
        update_consensus(args.decision_id, args.proposal, session_id, avg_conf/100.0)
        print(f"[RECALL] Decision {args.decision_id} persisted to consensus ledger.")

    return 0 if outcome != "REJECTED" else 1

if __name__ == "__main__":
    raise SystemExit(main())
