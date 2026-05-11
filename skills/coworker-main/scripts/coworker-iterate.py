#!/usr/bin/env python3
"""
Sequential multi-turn refinement tool.
Spawns a room, runs N turns of a single agent, and checks for convergence.
"""

from __future__ import annotations

import argparse
import datetime
import os
import pathlib
import subprocess
import sys
import tempfile
import time

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import (
    WAIT_BANNER,
    CoworkSearch,
    check_similarity,
    ensure_cowork_init,
    find_skill_root,
    format_result_section,
    infer_project_root,
    log_session,
    read_room_state,
    run_with_preview,
    write_atomic_turn,
)

def main() -> int:
    parser = argparse.ArgumentParser(description="Single agent sequential refinement loop.")
    parser.add_argument("--paths", nargs="+", required=True, help="Files to analyze")
    parser.add_argument("--task", required=True, help="The task to iterate on")
    parser.add_argument("--max-turns", type=int, default=3)
    parser.add_argument("--provider", choices=["opencode", "goose", "ollama", "gemini", "codex"], default="gemini")
    parser.add_argument("--timeout-sec", type=int, default=180)
    args = parser.parse_args()

    project_root = infer_project_root(args.paths, fallback=os.getcwd())
    root = ensure_cowork_init(project_root)
    skill_root = find_skill_root()
    task_scripts = skill_root / "coworker-main" / "scripts"
    
    # Create a unique room for this iteration session
    ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    session_id = f"{ts_str}_iterate_{os.getpid()}"
    room_dir = root / ".cowork" / "rooms" / session_id
    room_dir.mkdir(parents=True, exist_ok=True)

    script_map = {
        "opencode": "ask-opencode.py",
        "goose": "ask-goose.py",
        "ollama": "ask-ollama.py",
        "gemini": "ask-gemini.py",
        "codex": "ask-codex.py"
    }
    helper_script = str(task_scripts / script_map[args.provider])
    
    # Autonomous Search: Retrieve context once for the iteration
    autonomous_context = ""
    try:
        search = CoworkSearch(root)
        autonomous_context = search.get_relevant_context(args.task)
    except Exception:
        pass

    prev_content = ""
    turns_data = []
    results_metadata = []

    print(f"=== ITERATE SESSION: {session_id} ===", file=sys.stderr)
    print(f"Room: {room_dir}\n", file=sys.stderr)

    try:
        for turn in range(1, args.max_turns + 1):
            print(f"--- TURN {turn}/{args.max_turns} ---", file=sys.stderr)
            
            room_context = read_room_state(room_dir)
            
            if turn == 1:
                instruction = f"Initial Task: {args.task}"
            else:
                instruction = (
                    f"Task: {args.task}\n\n"
                    "CRITIQUE the previous turn in the room_context and provide a significantly improved version. "
                    "Address any logical gaps, naming inconsistencies, or missing edge cases."
                )

            prompt_parts = []
            if room_context:
                prompt_parts.append(f"Room context:\n{room_context}")
            if autonomous_context:
                prompt_parts.append(autonomous_context)
            prompt_parts.append(instruction)
            prompt = "\n\n".join(prompt_parts)

            cmd = [
                "python3", helper_script, 
                "--paths", *args.paths, 
                "--question", prompt,
                "--timeout-sec", str(args.timeout_sec)
            ]

            # Re-inject context so sub-agents don't search themselves
            if autonomous_context:
                cmd.extend(["--autonomous-context", autonomous_context])

            try:
                rc, out, err, _, _ = run_with_preview(
                    cmd,
                    env_bundle=None,
                    timeout_sec=args.timeout_sec,
                    preview_lines=10,
                    cwd=str(project_root),
                    wait_banner=WAIT_BANNER,
                    stdout_preview_label=f"[{args.provider}] "
                )
                failure_kind = "timeout" if rc == 124 else ("provider" if rc != 0 else None)
            except subprocess.TimeoutExpired:
                rc, out, err = 124, "", f"[TIMEOUT ERROR: {args.provider} did not return within {args.timeout_sec} seconds.]"
                failure_kind = "timeout"

            if rc != 0:
                print(f"[ERROR: turn {turn} failed with exit code {rc}]", file=sys.stderr)
                if err: print(err, file=sys.stderr)
                results_metadata.append({"name": args.provider, "rc": rc, "failure_kind": failure_kind})
                break

            # Write turn to room
            write_atomic_turn(room_dir, args.provider, out, turn)
            turns_data.append((args.provider, out))
            results_metadata.append({"name": args.provider, "rc": rc, "failure_kind": failure_kind})

            # Convergence Check (Similarity)
            if turn > 1:
                similarity = check_similarity(prev_content, out)
                print(f"[Turn {turn} similarity: {similarity:.2f}]", file=sys.stderr)
                if similarity > 0.95:
                    print("[CONVERGENCE DETECTED: Early exit.]", file=sys.stderr)
                    break
            
            prev_content = out

        # 4. Log the final result
        full_transcript = "\n\n".join([f"## Turn {idx+1} ({p})\n\n{text}" for idx, (p, text) in enumerate(turns_data)])
        
        final_id = log_session(
            schema="iterate",
            transcript=full_transcript,
            state={
                "task": args.task,
                "provider": args.provider,
                "max_turns": args.max_turns,
                "turns_completed": len(turns_data),
                "room_dir": str(room_dir),
                "results": results_metadata
            },
            project_root=root
        )
        print(f"\nFinal session logged to: .cowork/sessions/{final_id}.md", file=sys.stderr)
        
        # Output the very last turn to stdout
        if turns_data:
            print(turns_data[-1][1])

    finally:
        # Cleanup room
        import shutil
        shutil.rmtree(room_dir, ignore_errors=True)

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
