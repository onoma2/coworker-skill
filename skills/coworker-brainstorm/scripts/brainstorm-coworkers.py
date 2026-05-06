#!/usr/bin/env python3
"""Run both coworker analysis helpers and print a combined bundle.

This is intended as a deterministic orchestration wrapper for brainstorm tasks:
1. run opencode coworker analysis
2. run goose coworker analysis
3. print both outputs in a stable format for local review
"""

from __future__ import annotations

import argparse
import pathlib
import re
import selectors
import subprocess
import sys
import time


def _repo_root_from_script() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parents[3]


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
WAIT_BANNER = "[wrapper] WAIT FOR BOTH COWORKER RUNS TO FINISH. DO NOT SYNTHESIZE EARLY."
WAIT_REMINDER_SEC = 20


def _visible_text(text: str) -> str:
    return _ANSI_RE.sub("", text).strip()


def _run(
    cmd: list[str], cwd: pathlib.Path, name: str, preview_lines: int, timeout_sec: int
) -> tuple[int, str, str]:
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
            print(WAIT_BANNER, file=sys.stderr)
    return proc.returncode, "".join(out_head) + out_rest, "".join(err_head) + err_rest


def _section(name: str, rc: int, out: str, err: str) -> str:
    status = "success" if rc == 0 else "failure"
    parts = [f"=== {name} ===", f"[status={status} exit_code={rc}]"]
    if out.strip():
        parts.append(out.rstrip())
    else:
        parts.append("[no stdout]")
    if err.strip():
        parts.append(f"--- {name} STDERR ---")
        parts.append(err.rstrip())
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run both opencode and goose coworker analysis for one question"
    )
    parser.add_argument("--paths", nargs="+", required=True, help="Files to analyze")
    parser.add_argument("--question", required=True, help="One narrow brainstorm question")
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
        help="Pass this timeout through to both coworker analysis helpers",
    )
    parser.add_argument(
        "--preview-lines",
        type=int,
        default=10,
        help="Preview up to this many non-empty lines from each coworker before buffering the rest",
    )
    parser.add_argument(
        "--opencode-helper",
        default="skills/coworker-task/scripts/ask-opencode.py",
        help="Path to the opencode analysis helper, relative to repo root unless absolute",
    )
    parser.add_argument(
        "--goose-helper",
        default="skills/coworker-task/scripts/ask-goose.py",
        help="Path to the goose analysis helper, relative to repo root unless absolute",
    )
    args = parser.parse_args()

    repo_root = _repo_root_from_script()

    opencode_helper = pathlib.Path(args.opencode_helper)
    if not opencode_helper.is_absolute():
        opencode_helper = repo_root / opencode_helper

    goose_helper = pathlib.Path(args.goose_helper)
    if not goose_helper.is_absolute():
        goose_helper = repo_root / goose_helper

    opencode_cmd = [
        "python3",
        str(opencode_helper),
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
        opencode_cmd.append("--pure")

    goose_cmd = [
        "python3",
        str(goose_helper),
        "--paths",
        *args.paths,
        "--question",
        args.question,
        "--timeout-sec",
        str(args.timeout_sec),
        "--preview-lines",
        str(args.preview_lines),
    ]

    op_rc, op_out, op_err = _run(
        opencode_cmd, repo_root, "OPENCODE", args.preview_lines, args.timeout_sec
    )
    goose_rc, goose_out, goose_err = _run(
        goose_cmd, repo_root, "GOOSE", args.preview_lines, args.timeout_sec
    )

    print(_section("OPENCODE", op_rc, op_out, op_err))
    print()
    print(_section("GOOSE", goose_rc, goose_out, goose_err))

    if op_rc != 0 and goose_rc != 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
