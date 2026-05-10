#!/usr/bin/env python3
"""Delegate explicit file analysis to `codex run`.

This keeps the user's original Kimi-style interface:
  - pass explicit paths
  - ask one question
  - get one concise answer back
"""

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
    CoworkSearch,
    PromptPayload,
    build_provider_result,
    build_codex_env,
    check_recursion_guard,
    ensure_binary,
    get_consensus_summary_text,
    get_coworker_guidelines_text,
    get_model_for_role,
    get_recent_history_text,
    looks_like_codex_failure,
    looks_like_env_failure,
    read_corpus,
    render_analysis_prompt,
    resolve_text_input,
    run_with_preview,
    validate_existing_paths,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze files using Codex")
    parser.add_argument("--paths", nargs="*", help="Files to analyze")
    parser.add_argument("--question", help="Question about the files")
    parser.add_argument(
        "--question-file",
        help="Read the question from a file instead of --question",
    )
    parser.add_argument(
        "question_text",
        nargs="?",
        help="Positional fallback for the question when --question is omitted",
    )
    parser.add_argument(
        "--system",
        default="You are a technical analyst. Be brief and grounded in the provided files.",
        help="Override the default system prompt",
    )
    parser.add_argument(
        "--model",
        help="Codex model to use (default: codex-cli via .cowork/config.json or profiles)",
    )
    parser.add_argument(
        "--codex-bin",
        default="codex",
        help="Path to the codex executable",
    )
    parser.add_argument(
        "--timeout-sec",
        type=int,
        default=300,
        help="Kill the delegated CLI if it does not return within this many seconds",
    )
    parser.add_argument(
        "--autonomous-context",
        help="Extra context from technical memory to ground the answer",
    )
    parser.add_argument(
        "--preview-lines",
        type=int,
        default=10,
        help="Stream up to this many non-empty preview lines from the delegated CLI immediately",
    )
    args = parser.parse_args()

    # 0. Recursion Guard
    check_recursion_guard()

    try:
        args.codex_bin = ensure_binary(args.codex_bin)
    except FileNotFoundError:
        print(f"[ENVIRONMENT ERROR: {args.codex_bin} not found on PATH]", file=sys.stderr)
        return 127

    try:
        args.paths = validate_existing_paths(args.paths or [])
        args.question = resolve_text_input(
            [args.question, args.question_text],
            args.question_file,
            direct_flag="--question",
            file_flag="--question-file",
        )
        
        # Autonomous Search
        if not args.autonomous_context:
            try:
                search = CoworkSearch()
                args.autonomous_context = search.get_relevant_context(args.question)
            except Exception:
                pass

    except (ValueError, OSError) as exc:
        print(f"[CONFIG ERROR: {exc}]", file=sys.stderr)
        return 2

    # 1. Resolve Model
    model = args.model or get_model_for_role("ask-codex", "codex")

    # 2. Render Prompt
    prompt = render_analysis_prompt(
        PromptPayload(
            mode="analysis",
            primary_text=args.question,
            system=args.system,
            corpus=read_corpus(args.paths),
            guidelines=get_coworker_guidelines_text(),
            consensus=get_consensus_summary_text(),
            history=get_recent_history_text(),
            autonomous_context=args.autonomous_context or "",
            use_attached_files=False,
        )
    )

    # 3. Setup Isolated Environment
    env_bundle = build_codex_env("codex")

    # 4. Execute Headless Codex
    # Using 'codex run' as designed
    cmd = [args.codex_bin, "run", "--input", "-", "--output-format", "json"]
    if model:
        cmd.extend(["--model", model])

    try:
        # We need to pipe the prompt to stdin
        # run_with_preview doesn't support stdin easily yet, let's adapt it or use direct popen
        # For now, let's use subprocess.Popen directly within run_with_preview's style
        
        # Actually, let's implement a simple stdin pass-through if we can
        returncode, out, err, out_head_len, err_head_len = run_with_preview(
            cmd,
            env_bundle=env_bundle,
            timeout_sec=args.timeout_sec,
            preview_lines=args.preview_lines,
            cwd=os.getcwd(),
            wait_banner=WAIT_BANNER,
            stdin_text=prompt
        )

        result = build_provider_result(
            "codex",
            returncode,
            out,
            err,
            stdout_head_len=out_head_len,
            stderr_head_len=err_head_len,
        )

        if result.ok:
            print(result.stdout)
        else:
            if result.failure_kind == "environment":
                print(f"[ENVIRONMENT ERROR: {err[:err_head_len].strip()}]", file=sys.stderr)
            elif result.failure_kind == "provider":
                print(f"[PROVIDER ERROR: {err[:err_head_len].strip()}]", file=sys.stderr)
            else:
                print(f"[RUNTIME ERROR: exit code {returncode}]", file=sys.stderr)
                if err[err_head_len:]:
                    print(err[err_head_len:].rstrip(), file=sys.stderr)
        
        if not result.ok and result.failure_kind == "provider":
            return 1
        return result.returncode

    finally:
        if env_bundle:
            shutil.rmtree(env_bundle.base_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
