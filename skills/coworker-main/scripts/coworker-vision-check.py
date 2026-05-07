#!/usr/bin/env python3
"""Project Health 'Grill Me' orchestrator.

Computes Parity, Drift, and Scope Creep metrics by comparing 
the current repo state against .cowork/VISION.md.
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
        ensure_cowork_init,
        find_skill_root,
        format_result_section,
        get_consensus_summary,
        get_coworker_guidelines,
        get_recent_history,
        get_vision_summary,
        log_session,
        run_with_preview,
    )
except ImportError:
    print("[FATAL ERROR: coworker_lib.py not found]", file=sys.stderr)
    sys.exit(1)

GRILL_SYSTEM = (
    "You are an ADVERSARIAL project auditor. Your goal is to find 'Launch Drift' "
    "and 'Scope Creep'. Compare the provided product_vision against the "
    "implementation and consensus_ledger.\n\n"
    "You MUST output exactly three metrics in this format:\n"
    "<metrics>\n"
    "parity: 0-100\n"
    "drift: 0-100\n"
    "creep: 0-100\n"
    "</metrics>\n\n"
    "Provide a BRIEF, high-signal rationale for each score. "
    "Be pessimistic. Highlight where the project is moving away from its soul."
)

def main() -> int:
    parser = argparse.ArgumentParser(description="Grill the project vision and health.")
    parser.add_argument("--paths", nargs="*", help="Specific files to audit (defaults to everything in .cowork)")
    parser.add_argument(
        "--providers",
        nargs="+",
        choices=["opencode", "goose", "ollama", "gemini"],
        default=["gemini", "ollama"],
        help="Which coworker providers to use for the audit",
    )
    parser.add_argument("--timeout-sec", type=int, default=180)
    args = parser.parse_args()

    root = ensure_cowork_init()
    skill_root = find_skill_root()
    task_scripts = skill_root / "coworker-main" / "scripts"
    
    vision = get_vision_summary()
    if not vision:
        print("[ERROR] .cowork/VISION.md not found. Cannot grill project health.", file=sys.stderr)
        return 1

    guidelines = get_coworker_guidelines()
    memory = get_consensus_summary() + get_recent_history()
    
    script_map = {
        "opencode": "ask-opencode.py",
        "goose": "ask-goose.py",
        "ollama": "ask-ollama.py",
        "gemini": "ask-gemini.py"
    }

    # If no paths provided, provide the core repo instructions and config
    if not args.paths:
        args.paths = ["GEMINI.md", "AGENTS-coworker.md", ".cowork/config.json"]

    print_lock = threading.Lock()
    results = {}

    def _worker(name: str) -> tuple[str, int, str, str]:
        helper_script = str(task_scripts / script_map[name])
        prompt = f"{guidelines}{memory}{vision}\nAnalyze project health against the product_vision above."
        
        cmd = ["python3", helper_script, "--paths", *args.paths, "--question", prompt, "--system", GRILL_SYSTEM, "--timeout-sec", str(args.timeout_sec)]
        
        rc, out, err, _, _ = run_with_preview(
            cmd, env_bundle=None, timeout_sec=args.timeout_sec, preview_lines=5,
            cwd=os.getcwd(), print_lock=print_lock,
            stdout_preview_label=f"[{name}] ", wait_banner=WAIT_BANNER
        )
        return name, rc, out, err

    print(f"=== GRILL ME: Project Health Audit ===", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=len(args.providers)) as executor:
        futures = [executor.submit(_worker, name) for name in args.providers]
        for future in futures:
            name, rc, out, err = future.result()
            results[name] = (rc, out, err)

    final_transcript = []
    for name, (rc, out, err) in results.items():
        final_transcript.append(format_result_section(name, rc, out, err))

    # Log the session
    session_id = log_session(
        schema="grill-me",
        transcript="\n\n".join(final_transcript),
        state={"providers": args.providers, "paths": args.paths}
    )

    print("\n" + "\n\n".join(final_transcript))
    print(f"\nAudit complete. Session logged: {session_id}")
    
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
