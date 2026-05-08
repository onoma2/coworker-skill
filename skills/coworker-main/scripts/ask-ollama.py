#!/usr/bin/env python3
"""Delegate explicit file analysis to `ollama run`."""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import (
    WAIT_BANNER,
    build_provider_result,
    build_ollama_env,
    ensure_binary,
    get_consensus_summary,
    get_coworker_guidelines,
    get_model_for_role,
    get_recent_history,
    read_corpus,
    resolve_text_input,
    strip_thought_blocks,
    validate_existing_paths,
)


DEFAULT_SYSTEM = (
    "You are a precise code/document analyst. Read only the provided corpus "
    "and answer the question concisely. Quote file paths and line numbers "
    "when relevant. Output structured bullets, not prose. Keep the answer "
    "under 800 words. If the corpus is insufficient, say so explicitly. "
    "NEVER begin with conversational filler like 'Here is the analysis'. "
    "Start immediately with the first bullet point."
)


def _build_prompt(corpus: str, question: str, system: str, guidelines: str = "", memory: str = "") -> str:
    return (
        f"{guidelines}{memory}{system}\n\n"
        "Use only the corpus below.\n\n"
        f"<corpus>\n{corpus}\n</corpus>\n\n"
        f"Question: {question}\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Ask ollama to read explicit files and answer one question. "
            "Exit codes: 0 success, 1 runtime/provider failure, 124 timeout, "
            "127 missing executable."
        )
    )
    parser.add_argument("--paths", nargs="+", required=True, help="Files to read")
    parser.add_argument("--question", help="What to extract or answer")
    parser.add_argument(
        "--question-file",
        help="Read the question text from a file instead of --question",
    )
    parser.add_argument(
        "question_text",
        nargs="?",
        help="Positional fallback for the question text when --question is omitted",
    )
    parser.add_argument(
        "--system",
        default=DEFAULT_SYSTEM,
        help="Override the default analysis instructions",
    )
    parser.add_argument(
        "--ollama-bin",
        default="ollama",
        help="Path to the ollama executable",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("COWORKER_OLLAMA_MODEL", get_model_for_role("ask-ollama", "ollama", "deepseek-v4-flash:cloud")),
        help="Ollama model to use (default: deepseek-v4-flash:cloud via env var or .cowork/config.json)",
    )
    parser.add_argument(
        "--timeout-sec",
        type=int,
        default=180,
        help="Kill the delegated CLI if it does not return within this many seconds",
    )
    parser.add_argument(
        "--preview-lines",
        type=int,
        default=10,
        help="Stream up to this many non-empty preview lines from the delegated CLI immediately",
    )
    args = parser.parse_args()

    try:
        args.ollama_bin = ensure_binary(args.ollama_bin)
    except FileNotFoundError:
        print("[ERROR: ollama executable not found]", file=sys.stderr)
        return 127
    try:
        args.paths = validate_existing_paths(args.paths)
        args.question = resolve_text_input(
            [args.question, args.question_text],
            args.question_file,
            direct_flag="--question",
            file_flag="--question-file",
        )
    except (ValueError, OSError) as exc:
        print(f"[CONFIG ERROR: {exc}]", file=sys.stderr)
        return 2

    guidelines = get_coworker_guidelines()
    memory = get_consensus_summary() + get_recent_history()
    corpus = read_corpus(args.paths)
    prompt = _build_prompt(corpus, args.question, args.system, guidelines, memory)

    env_bundle = build_ollama_env("ollama")

    cmd = [
        args.ollama_bin,
        "run",
        args.model,
        "--nowordwrap",
    ]

    print(WAIT_BANNER, file=sys.stderr)
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env_bundle.env,
    )

    try:
        # We don't use run_with_preview here easily because we need to pipe stdin
        # To keep it simple for now, we'll just communicate
        # If we wanted preview, we'd need to thread stdin through run_with_preview
        # Since we send the whole prompt at once, communicate is fine.
        # But we lose the preview. Let's just use communicate for simplicity
        # or implement a custom loop.
        # Actually, let's adapt run_with_preview for stdin later if needed,
        # for now communicate is safest.
        
        # Write the prompt to stdin and close it, so Ollama knows we are done sending input
        # Note: ollama might take some time to start generating.
        out, err = proc.communicate(input=prompt, timeout=args.timeout_sec)
        returncode = proc.returncode
        out_head_len, err_head_len = 0, 0
    except subprocess.TimeoutExpired:
        proc.kill()
        print(
            f"[TIMEOUT ERROR: ollama did not return within {args.timeout_sec} seconds.]",
            file=sys.stderr,
        )
        return 124
    except FileNotFoundError:
        print("[ERROR: ollama executable not found]", file=sys.stderr)
        return 127
    except Exception as exc:
        print(f"[ERROR: failed to execute ollama: {exc}]", file=sys.stderr)
        return 1

    if out:
        rest_out = strip_thought_blocks(out)
        if rest_out.strip():
            print(rest_out.rstrip())
    result = build_provider_result("ollama", returncode, out, err)
    if not result.ok and err:
        if result.needs_escalation:
            print(
                "[ENVIRONMENT ERROR: ollama failed due to local state/log/permission setup. "
                "Retry this helper with escalated permissions.]",
                file=sys.stderr,
            )
        print(err.rstrip(), file=sys.stderr)
    if not result.ok and result.failure_kind == "provider":
        return 1
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
