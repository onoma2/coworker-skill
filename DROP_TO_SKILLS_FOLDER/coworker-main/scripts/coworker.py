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
import shutil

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

def print_setup_guide():
    print("\n\x1b[33m--- COWORKER SETUP GUIDE ---\x1b[0m", file=sys.stderr)
    print("No AI providers detected on your PATH. Install at least one to continue:\n", file=sys.stderr)
    print("\x1b[32m1. Gemini (Recommended)\x1b[0m", file=sys.stderr)
    print("   Run: npm install -g @google/gemini-cli", file=sys.stderr)
    print("   Auth: export GOOGLE_API_KEY=your_key\n", file=sys.stderr)
    print("\x1b[32m2. Ollama (Local)\x1b[0m", file=sys.stderr)
    print("   Download: https://ollama.com", file=sys.stderr)
    print("   Run: ollama run deepseek-v4-flash:cloud (or any model)\n", file=sys.stderr)
    print("\x1b[32m3. Opencode\x1b[0m", file=sys.stderr)
    print("   Run: brew install opencode-go/tap/opencode\n", file=sys.stderr)
    print("\x1b[32m4. Codex\x1b[0m", file=sys.stderr)
    print("   Run: npm install -g @openai/codex-cli\n", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Zero-config coworker call.")
    parser.add_argument("prompt", help="The request for the coworker")
    parser.add_argument("--context", nargs="*", help="Optional files to attach")
    parser.add_argument("--provider", help="Provider to use (gemini, codex, ollama, opencode)")
    parser.add_argument("--all", action="store_true", help="Run as a swarm (brainstorm)")
    args = parser.parse_args()

    # 1. Check for installed providers
    installed_providers = []
    for p in ["gemini", "codex", "ollama", "opencode"]:
        if os.path.exists(shutil.which(p) or "/dev/null"):
            installed_providers.append(p)
            
    if not installed_providers:
        print_setup_guide()
        return 1

    # 2. Resolve requested provider
    provider = args.provider
    if not provider:
        # Default to gemini if installed, else first available
        provider = "gemini" if "gemini" in installed_providers else installed_providers[0]
        
    if provider not in ["gemini", "codex", "ollama", "opencode"]:
        print(f"[ERROR] Unsupported provider: {provider}. Choices: gemini, codex, ollama, opencode", file=sys.stderr)
        return 1

    if provider not in installed_providers:
        print(f"[ERROR] Provider '{provider}' is not installed.", file=sys.stderr)
        print_setup_guide()
        return 1

    # 3. Force Easy Mode
    os.environ["COWORKER_RIGOR"] = "easy"
    
    print(f"\x1b[34m[ULTRA-EASY] Stateless execution. Using provider: {provider}\x1b[0m", file=sys.stderr)
    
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
        helper = wrapper_map[mode][provider]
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
