#!/usr/bin/env python3
"""
'Ultra-Easy Mode' entry point. 
Usage: coworker "fix this" [--context files...] [--provider p]
"""

import argparse
import os
import pathlib
import sys
import datetime

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import (
    detect_mode,
    render_stateless_prompt,
    activate_session,
    is_easy_mode,
    WAIT_BANNER
)

def main():
    parser = argparse.ArgumentParser(description="Zero-config coworker call.")
    parser.add_argument("prompt", help="The request for the coworker")
    parser.add_argument("--context", nargs="*", help="Optional files to attach")
    parser.add_argument("--provider", default="gemini", help="Provider to use (gemini, codex, ollama, opencode)")
    parser.add_argument("--all", action="store_true", help="Run as a swarm (brainstorm)")
    args = parser.parse_args()

    # 1. Force Easy Mode
    os.environ["COWORKER_RIGOR"] = "easy"
    
    print(f"\x1b[34m[ULTRA-EASY] Stateless execution. No decision recorded in ledger.\x1b[0m", file=sys.stderr)
    
    # 2. Detect Mode
    mode = detect_mode(args.prompt)
    
    # 3. Build Prompt
    prompt = render_stateless_prompt(args.prompt, args.context)
    
    # 4. Resolve Wrapper
    # In Ultra-Easy mode, we try to use the most relevant existing wrapper but bypass vault
    wrapper_map = {
        "ask": {
            "gemini": "ask-gemini.py",
            "codex": "ask-codex.py",
            "ollama": "ask-ollama.py",
            "opencode": "ask-opencode.py"
        },
        "task": {
            "gemini": "task-gemini.py",
            "codex": "task-codex.py",
            "ollama": "task-ollama.py",
            "opencode": "task-opencode.py"
        }
    }
    
    if args.all:
        helper = "brainstorm-coworkers.py"
        cmd_args = ["--question", prompt, "--providers", "goose", "codex"]
    else:
        helper = wrapper_map[mode][args.provider]
        if mode == "ask":
            cmd_args = ["--question", prompt]
        else:
            # For Task, we need a target. If none found, we use a temp one or ask user.
            # For Ultra-Easy, we'll try to find a path in the prompt or just print to stdout.
            target = "generated_output.txt"
            print(f"[ULTRA-EASY] Mode: TASK. Writing to {target}", file=sys.stderr)
            cmd_args = ["--spec", prompt, "--target", target]

    # Add context files if any
    if args.context:
        cmd_args.extend(["--paths"] + args.context)

    # 5. Execute with session activation (for safe_file_write bypass)
    session_id = f"ultra-easy-{datetime.datetime.now().strftime('%H%M%S')}"
    
    import subprocess
    helper_path = lib_dir / helper
    
    try:
        # We call the wrapper script with --autonomous-context empty to avoid search
        env = os.environ.copy()
        env["COWORKER_RIGOR"] = "easy"
        
        full_cmd = [sys.executable, str(helper_path)] + cmd_args
        
        # In Ultra-Easy mode, we just stream everything
        subprocess.run(full_cmd, env=env, check=True)
        
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Coworker call failed with exit code {e.returncode}", file=sys.stderr)
        return e.returncode
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1

    return 0

if __name__ == "__main__":
    sys.exit(main())
