#!/usr/bin/env python3
"""Run multiple coworker analysis helpers and print a combined bundle.

This is intended as a deterministic orchestration wrapper for brainstorm tasks:
1. run selected coworker analysis (opencode, goose, ollama, gemini)
2. print outputs in a stable format for local review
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
        CoworkSearch,
        build_provider_result,
        find_skill_root,
        format_result_section,
        infer_project_root,
        log_session,
        run_with_preview,
    )
except ImportError:
    # Minimal fallbacks for robustness if lib is missing
    WAIT_BANNER = "[wrapper] WAIT FOR WRAPPER TO FINISH."
    def find_skill_root() -> pathlib.Path:
        return pathlib.Path(__file__).resolve().parents[2]
    def build_provider_result(provider: str, returncode: int, stdout: str, stderr: str, **_: object):
        return type("ProviderRunResultFallback", (), {
            "provider": provider,
            "returncode": returncode,
            "stdout": stdout,
            "stderr": stderr,
            "failure_kind": None,
            "ok": returncode == 0,
        })()
    def format_result_section(name: str, rc: int, out: str, err: str, failure_kind: str | None = None) -> str:
        return f"=== {name} ===\n[rc={rc}]\n{out}\n{err}"
    def infer_project_root(paths, fallback=None):
        return pathlib.Path(fallback or os.getcwd())
    def log_session(*args, **kwargs):
        return "none"
    def run_with_preview(*args, **kwargs):
        raise ImportError("coworker_lib.py not found")

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run selected coworker analysis for one question"
    )
    parser.add_argument("--paths", nargs="+", required=True, help="Files to analyze")
    parser.add_argument("--question", required=True, help="One narrow brainstorm question")
    parser.add_argument(
        "--providers",
        nargs="+",
        choices=["opencode", "goose", "ollama", "gemini"],
        default=["opencode", "goose", "ollama", "gemini"],
        help="Which coworker providers to run",
    )
    parser.add_argument(
        "--max-parallel",
        type=int,
        default=2,
        help="Maximum number of coworker processes to run in parallel",
    )
    parser.add_argument(
        "--dir",
        default=".",
        help="Working directory to pass through to the opencode helper",
    )
    parser.add_argument(
        "--pure",
        action="store_true",
        help="Pass --pure through to the opencode helper",
    )
    parser.add_argument(
        "--timeout-sec",
        type=int,
        default=180,
        help="Pass this timeout through to all coworker analysis helpers",
    )
    parser.add_argument(
        "--preview-lines",
        type=int,
        default=10,
        help="Preview up to this many non-empty lines from each coworker before buffering the rest",
    )
    
    skill_root = find_skill_root()
    main_scripts = skill_root / "coworker-main" / "scripts"

    parser.add_argument(
        "--opencode-helper",
        default=str(main_scripts / "ask-opencode.py"),
        help="Path to the opencode analysis helper",
    )
    parser.add_argument(
        "--goose-helper",
        default=str(main_scripts / "ask-goose.py"),
        help="Path to the goose analysis helper",
    )
    parser.add_argument(
        "--ollama-helper",
        default=str(main_scripts / "ask-ollama.py"),
        help="Path to the ollama analysis helper",
    )
    parser.add_argument(
        "--gemini-helper",
        default=str(main_scripts / "ask-gemini.py"),
        help="Path to the gemini analysis helper",
    )
    args = parser.parse_args()

    helpers = {
        "opencode": pathlib.Path(args.opencode_helper),
        "goose": pathlib.Path(args.goose_helper),
        "ollama": pathlib.Path(args.ollama_helper),
        "gemini": pathlib.Path(args.gemini_helper),
    }
    project_root = infer_project_root(args.paths, fallback=os.getcwd())

    # Perform Autonomous Search once for the entire brainstorm
    autonomous_context = ""
    try:
        search = CoworkSearch(project_root)
        autonomous_context = search.get_relevant_context(args.question)
    except Exception:
        pass

    commands = {}
    if "opencode" in args.providers:
        cmd = ["python3", str(helpers["opencode"]), "--paths", *args.paths, "--question", args.question, "--dir", args.dir, "--timeout-sec", str(args.timeout_sec), "--preview-lines", str(args.preview_lines)]
        if args.pure: cmd.append("--pure")
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["OPENCODE"] = cmd

    if "goose" in args.providers:
        cmd = ["python3", str(helpers["goose"]), "--paths", *args.paths, "--question", args.question, "--timeout-sec", str(args.timeout_sec), "--preview-lines", str(args.preview_lines)]
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["GOOSE"] = cmd

    if "ollama" in args.providers:
        cmd = ["python3", str(helpers["ollama"]), "--paths", *args.paths, "--question", args.question, "--timeout-sec", str(args.timeout_sec), "--preview-lines", str(args.preview_lines)]
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["OLLAMA"] = cmd

    if "gemini" in args.providers:
        cmd = ["python3", str(helpers["gemini"]), "--paths", *args.paths, "--question", args.question, "--timeout-sec", str(args.timeout_sec), "--preview-lines", str(args.preview_lines)]
        if autonomous_context: cmd.extend(["--autonomous-context", autonomous_context])
        commands["GEMINI"] = cmd

    print_lock = threading.Lock()
    results = {}

    def _worker(name: str, cmd: list[str]):
        rc, out, err, out_head_len, err_head_len = run_with_preview(
            cmd, 
            env_bundle=None, 
            timeout_sec=args.timeout_sec, 
            preview_lines=args.preview_lines,
            cwd=project_root,
            print_lock=print_lock,
            stdout_preview_label=f"[preview {name} stdout] ",
            stderr_preview_label=f"[preview {name} stderr] ",
            wait_banner=WAIT_BANNER
        )
        return name, build_provider_result(
            name.lower(),
            rc,
            out,
            err,
            stdout_head_len=out_head_len,
            stderr_head_len=err_head_len,
        )

    if len(commands) > 1 and args.max_parallel > 1:
        with ThreadPoolExecutor(max_workers=min(args.max_parallel, len(commands))) as executor:
            futures = [executor.submit(_worker, name, cmd) for name, cmd in commands.items()]
            for future in futures:
                name, result = future.result()
                results[name] = result
    else:
        for name, cmd in commands.items():
            name, result = _worker(name, cmd)
            results[name] = result

    final_output = []
    for name in ["OPENCODE", "GOOSE", "OLLAMA", "GEMINI"]:
        if name in results:
            result = results[name]
            section = format_result_section(
                name,
                result.returncode,
                result.stdout,
                result.stderr,
                failure_kind=result.failure_kind,
            )
            print(section)
            print()
            final_output.append(section)

    # Automatically log the session to .cowork/history/
    log_session(
        schema="brainstorm",
        transcript="\n\n".join(final_output),
        state={
            "question": args.question,
            "paths": args.paths,
            "providers": args.providers,
            "results": {
                name: {
                    "rc": result.returncode,
                    "status": "success" if result.ok else "failure",
                    "failure_kind": result.failure_kind,
                    "needs_escalation": getattr(result, "needs_escalation", False),
                }
                for name, result in results.items()
            }
        },
        project_root=project_root,
    )

    if any(not result.ok for result in results.values()):
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
