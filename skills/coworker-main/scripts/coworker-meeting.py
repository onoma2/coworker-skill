#!/usr/bin/env python3
"""Multi-agent dialogue/debate using a persistent Room pattern."""

from __future__ import annotations

import argparse
import datetime
import os
import pathlib
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import (
    WAIT_BANNER,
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
    parser = argparse.ArgumentParser(description="Multi-agent dialogue/debate.")
    parser.add_argument("--paths", nargs="+", required=True, help="Files to analyze")
    parser.add_argument("--topic", required=True, help="The topic or proposal for the meeting")
    parser.add_argument("--rounds", type=int, default=1, help="Number of rebuttal rounds after opening statements")
    parser.add_argument(
        "--providers",
        nargs="+",
        choices=["opencode", "goose", "ollama", "gemini"],
        default=["gemini", "ollama"],
        help="Which coworker providers to invite to the meeting",
    )
    parser.add_argument("--timeout-sec", type=int, default=180)
    args = parser.parse_args()

    root = ensure_cowork_init()
    skill_root = find_skill_root()
    task_scripts = skill_root / "coworker-main" / "scripts"
    
    # Create a unique room for this meeting
    ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    session_id = f"{ts_str}_meeting_{os.getpid()}"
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

    print_lock = threading.Lock()
    turns_data = []
    global_seq = 1

    print(f"=== MEETING SESSION: {session_id} ===", file=sys.stderr)
    print(f"Topic: {args.topic}", file=sys.stderr)
    print(f"Participants: {', '.join(args.providers)}", file=sys.stderr)
    print(f"Room: {room_dir}\n", file=sys.stderr)

    def _run_turn(name: str, instruction: str, seq: int) -> tuple[str, int, str, str]:
        helper_script = str(task_scripts / script_map[name])
        room_context = read_room_state(room_dir)
        prompt = f"{guidelines}{memory}\n<room_context>\n{room_context}\n</room_context>\n\n{instruction}"
        
        cmd = ["python3", helper_script, "--paths", *args.paths, "--question", prompt, "--timeout-sec", str(args.timeout_sec)]
        
        rc, out, err, _, _ = run_with_preview(
            cmd, env_bundle=None, timeout_sec=args.timeout_sec, preview_lines=5,
            cwd=os.getcwd(), print_lock=print_lock,
            stdout_preview_label=f"[{name}] ", wait_banner=WAIT_BANNER
        )
        
        if rc == 0:
            write_atomic_turn(room_dir, name, out, seq)
        return name, rc, out, err

    try:
        # Phase 1: Opening Statements (Parallel)
        print("--- PHASE 1: OPENING STATEMENTS ---", file=sys.stderr)
        with ThreadPoolExecutor(max_workers=len(args.providers)) as executor:
            futures = []
            for name in args.providers:
                instr = f"Meeting Topic: {args.topic}\n\nProvide your initial statement or analysis regarding this topic."
                futures.append(executor.submit(_run_turn, name, instr, global_seq))
                global_seq += 1
            
            for future in futures:
                name, rc, out, err = future.result()
                turns_data.append(format_result_section(name, rc, out, err))

        # Phase 2: Rebuttal Rounds (Sequential to allow responding to each other)
        for r in range(1, args.rounds + 1):
            print(f"\n--- PHASE 2: REBUTTAL ROUND {r}/{args.rounds} ---", file=sys.stderr)
            for name in args.providers:
                instr = f"Meeting Topic: {args.topic}\n\nReview the previous statements in the room_context. Provide a rebuttal or refinement. Address any points of disagreement or missing context from other participants."
                name, rc, out, err = _run_turn(name, instr, global_seq)
                global_seq += 1
                turns_data.append(format_result_section(name, rc, out, err))
                if rc != 0: break

        # Phase 3: Final Synthesis
        print("\n--- PHASE 3: FINAL SYNTHESIS ---", file=sys.stderr)
        moderator = args.providers[0]
        instr = f"Meeting Topic: {args.topic}\n\nSummarize the entire meeting. Identify key areas of consensus and any remaining points of dissent. Provide a final technical recommendation."
        name, rc, out, err = _run_turn(moderator, instr, global_seq)
        turns_data.append(format_result_section(f"{moderator} (Moderator)", rc, out, err))

        # Log to permanent history
        final_history_id = log_session(
            schema="meeting",
            transcript="\n\n".join(turns_data),
            state={
                "topic": args.topic,
                "participants": args.providers,
                "total_turns": len(turns_data),
                "room_path": str(room_dir)
            }
        )
        
        print(f"\nMeeting complete. Session logged: {final_history_id}")
        
    except KeyboardInterrupt:
        print("\n[INTERRUPTED] Cleaning up...", file=sys.stderr)
        return 130
    
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
