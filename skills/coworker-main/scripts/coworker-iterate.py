#!/usr/bin/env python3
"""Single agent sequential refinement loop using a persistent Room pattern."""

from __future__ import annotations

import argparse
import datetime
import os
import pathlib
import shutil
import sys

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import (
    WAIT_BANNER,
    check_similarity,
    ensure_cowork_init,
    find_skill_root,
    format_result_section,
    get_consensus_summary,
    get_coworker_guidelines,
    get_recent_history,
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
    parser.add_argument("--provider", choices=["opencode", "goose", "ollama", "gemini"], default="gemini")
    parser.add_argument("--timeout-sec", type=int, default=180)
    args = parser.parse_args()

    root = ensure_cowork_init()
    skill_root = find_skill_root()
    task_scripts = skill_root / "coworker-main" / "scripts"
    
    # Create a unique room for this iteration session
    ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    session_id = f"{ts_str}_iterate_{os.getpid()}"
    room_dir = root / ".cowork" / "rooms" / session_id
    room_dir.mkdir(parents=True, exist_ok=True)

    guidelines = get_coworker_guidelines()
    memory = get_consensus_summary() + get_recent_history()
    
    script_map = {
        "opencode": "ask-opencode.py",
        "goose": "ask-goose.py",
        "ollama": "ask-ollama.py",
        "gemini": "ask-gemini.py"
    }
    helper_script = str(task_scripts / script_map[args.provider])

    prev_content = ""
    turns_data = []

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

            prompt = f"{guidelines}{memory}\n<room_context>\n{room_context}\n</room_context>\n\n{instruction}"

            cmd = [
                "python3", helper_script, 
                "--paths", *args.paths, 
                "--question", prompt, 
                "--timeout-sec", str(args.timeout_sec)
            ]
            
            rc, out, err, _, _ = run_with_preview(
                cmd, env_bundle=None, timeout_sec=args.timeout_sec, preview_lines=5,
                cwd=os.getcwd(), wait_banner=WAIT_BANNER
            )
            
            if rc != 0:
                print(f"[ERROR] Turn {turn} failed with code {rc}", file=sys.stderr)
                break
                
            # Persist turn to the blackboard
            write_atomic_turn(room_dir, args.provider, out, turn)
            turns_data.append(format_result_section(args.provider, rc, out, err))
            
            # Check for convergence (stagnation)
            similarity = check_similarity(out, prev_content)
            if turn > 1 and similarity > 0.95:
                print(f"[CONVERGENCE] Turn {turn} similarity to previous: {similarity:.2f}. Refinement complete.", file=sys.stderr)
                break
                
            prev_content = out

        # Log to permanent history
        final_history_id = log_session(
            schema="iterate",
            transcript="\n\n".join(turns_data),
            state={
                "task": args.task, 
                "provider": args.provider, 
                "total_turns": len(turns_data),
                "room_path": str(room_dir)
            }
        )
        
        print(f"\nIteration complete. Session logged: {final_history_id}")
        
    except KeyboardInterrupt:
        print("\n[INTERRUPTED] Cleaning up...", file=sys.stderr)
        return 130
    
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
