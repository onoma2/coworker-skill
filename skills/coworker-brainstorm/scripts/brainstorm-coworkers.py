#!/usr/bin/env python3
"""Run multiple coworker analysis helpers and print a combined bundle.

This is intended as a deterministic orchestration wrapper for brainstorm tasks:
1. run selected coworker analysis (opencode, goose, ollama)
2. print outputs in a stable format for local review
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import selectors
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

def _find_lib_dir() -> pathlib.Path:
    """Find the directory containing coworker_lib.py globally or locally."""
    # 1. Try local dev depth
    local_path = pathlib.Path(__file__).resolve().parents[2] / "coworker-task" / "scripts"
    if (local_path / "coworker_lib.py").exists():
        return local_path
    # 2. Try global sibling depth (scripts/ sibling to coworker-task/scripts/)
    global_path = pathlib.Path(__file__).resolve().parents[2] / "coworker-task" / "scripts"
    if (global_path / "coworker_lib.py").exists():
        return global_path
    # 3. Fallback to same directory
    return pathlib.Path(__file__).resolve().parent

# Bootstrap coworker_lib import
lib_dir = _find_lib_dir()
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

try:
    from coworker_lib import strip_thought_blocks, find_skill_root
except ImportError:
    def strip_thought_blocks(text: str) -> str:
        return text
    def find_skill_root() -> pathlib.Path:
        return pathlib.Path(__file__).resolve().parents[2]

def _repo_root_from_script() -> pathlib.Path:
    return find_skill_root()

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
WAIT_BANNER = "[wrapper] WAIT FOR ALL COWORKER RUNS TO FINISH. DO NOT SYNTHESIZE EARLY."
WAIT_REMINDER_SEC = 20

def _visible_text(text: str) -> str:
    return _ANSI_RE.sub("", text).strip()

def _run(
    cmd: list[str], cwd: pathlib.Path, name: str, preview_lines: int, timeout_sec: int, print_lock: threading.Lock
) -> tuple[int, str, str]:
    with print_lock:
        print(WAIT_BANNER, file=sys.stderr)
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    start = time.monotonic()
    selector = selectors.DefaultSelector()
    if proc.stdout is not None:
        selector.register(proc.stdout, selectors.EVENT_READ, "stdout")
    if proc.stderr is not None:
        selector.register(proc.stderr, selectors.EVENT_READ, "stderr")

    out_head: list[str] = []
    err_head: list[str] = []
    shown_lines = 0
    last_reminder = start
    while selector.get_map() and shown_lines < preview_lines:
        remaining = timeout_sec - (time.monotonic() - start)
        if remaining <= 0:
            proc.kill()
            out_rest, err_rest = proc.communicate()
            err_timeout = (
                f"[TIMEOUT ERROR: {name} did not return within {timeout_sec} seconds.]\n"
            )
            return 124, "".join(out_head) + out_rest, "".join(err_head) + err_rest + err_timeout
        now = time.monotonic()
        if now - last_reminder >= WAIT_REMINDER_SEC:
            with print_lock:
                print(WAIT_BANNER, file=sys.stderr)
            last_reminder = now
        events = selector.select(timeout=min(5, remaining))
        if not events:
            break
        for key, _ in events:
            line = key.fileobj.readline()
            if line == "":
                selector.unregister(key.fileobj)
                continue
            visible = _visible_text(line)
            if visible:
                with print_lock:
                    print(f"[preview {name} {key.data}] {visible}", file=sys.stderr)
                shown_lines += 1
            if key.data == "stdout":
                out_head.append(line)
            else:
                err_head.append(line)

    while True:
        remaining = timeout_sec - (time.monotonic() - start)
        if remaining <= 0:
            proc.kill()
            out_rest, err_rest = proc.communicate()
            err_timeout = (
                f"[TIMEOUT ERROR: {name} did not return within {timeout_sec} seconds.]\n"
            )
            return 124, "".join(out_head) + out_rest, "".join(err_head) + err_rest + err_timeout
        try:
            out_rest, err_rest = proc.communicate(timeout=min(WAIT_REMINDER_SEC, remaining))
            break
        except subprocess.TimeoutExpired:
            with print_lock:
                print("[wrapper] still waiting...", file=sys.stderr)
    return proc.returncode, "".join(out_head) + out_rest, "".join(err_head) + err_rest

def _section(name: str, rc: int, out: str, err: str) -> str:
    status = "success" if rc == 0 else "failure"
    parts = [f"=== {name} ===", f"[status={status} exit_code={rc}]"]
    
    out_clean = strip_thought_blocks(out) if 'strip_thought_blocks' in globals() else out
    if out_clean.strip():
        parts.append(out_clean.rstrip())
    else:
        parts.append("[no stdout]")
        
    if rc != 0 and err.strip():
        parts.append(f"--- {name} STDERR ---")
        parts.append(err.rstrip())
    return "\n".join(parts)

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
    task_scripts = skill_root / "coworker-task" / "scripts"

    parser.add_argument(
        "--opencode-helper",
        default=str(task_scripts / "ask-opencode.py"),
        help="Path to the opencode analysis helper, relative to repo root unless absolute",
    )
    parser.add_argument(
        "--goose-helper",
        default=str(task_scripts / "ask-goose.py"),
        help="Path to the goose analysis helper, relative to repo root unless absolute",
    )
    parser.add_argument(
        "--ollama-helper",
        default=str(task_scripts / "ask-ollama.py"),
        help="Path to the ollama analysis helper, relative to repo root unless absolute",
    )
    parser.add_argument(
        "--gemini-helper",
        default=str(task_scripts / "ask-gemini.py"),
        help="Path to the gemini analysis helper, relative to repo root unless absolute",
    )
    args = parser.parse_args()

    repo_root = find_skill_root()

    helpers = {
        "opencode": pathlib.Path(args.opencode_helper),
        "goose": pathlib.Path(args.goose_helper),
        "ollama": pathlib.Path(args.ollama_helper),
        "gemini": pathlib.Path(args.gemini_helper),
    }

    for name, path in helpers.items():
        if not path.is_absolute():
            helpers[name] = repo_root / path

    commands = {}
    if "opencode" in args.providers:
        cmd = [
            "python3",
            str(helpers["opencode"]),
            "--paths",
            *args.paths,
            "--question",
            args.question,
            "--dir",
            args.dir,
            "--timeout-sec",
            str(args.timeout_sec),
            "--preview-lines",
            str(args.preview_lines),
        ]
        if args.pure:
            cmd.append("--pure")
        commands["OPENCODE"] = cmd

    if "goose" in args.providers:
        cmd = [
            "python3",
            str(helpers["goose"]),
            "--paths",
            *args.paths,
            "--question",
            args.question,
            "--timeout-sec",
            str(args.timeout_sec),
            "--preview-lines",
            str(args.preview_lines),
        ]
        commands["GOOSE"] = cmd

    if "ollama" in args.providers:
        cmd = [
            "python3",
            str(helpers["ollama"]),
            "--paths",
            *args.paths,
            "--question",
            args.question,
            "--timeout-sec",
            str(args.timeout_sec),
            "--preview-lines",
            str(args.preview_lines),
        ]
        commands["OLLAMA"] = cmd

    if "gemini" in args.providers:
        cmd = [
            "python3",
            str(helpers["gemini"]),
            "--paths",
            *args.paths,
            "--question",
            args.question,
            "--timeout-sec",
            str(args.timeout_sec),
            "--preview-lines",
            str(args.preview_lines),
        ]
        commands["GEMINI"] = cmd

    print_lock = threading.Lock()
    results = {}

    def _worker(name: str, cmd: list[str]) -> tuple[str, int, str, str]:
        # helpers are invoked from repo_root context to keep them happy
        rc, out, err = _run(cmd, pathlib.Path(os.getcwd()), name, args.preview_lines, args.timeout_sec, print_lock)
        return name, rc, out, err

    if len(commands) > 1 and args.max_parallel > 1:
        with ThreadPoolExecutor(max_workers=min(args.max_parallel, len(commands))) as executor:
            futures = [executor.submit(_worker, name, cmd) for name, cmd in commands.items()]
            for future in futures:
                name, rc, out, err = future.result()
                results[name] = (rc, out, err)
    else:
        for name, cmd in commands.items():
            name, rc, out, err = _worker(name, cmd)
            results[name] = (rc, out, err)

    for name in ["OPENCODE", "GOOSE", "OLLAMA", "GEMINI"]:
        if name in results:
            rc, out, err = results[name]
            print(_section(name, rc, out, err))
            print()

    if any(rc != 0 for rc, _, _ in results.values()):
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
