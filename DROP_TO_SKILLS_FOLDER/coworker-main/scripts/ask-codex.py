#!/usr/bin/env python3
"""Delegate explicit file analysis to `codex exec`.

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
import shutil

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
    infer_project_root,
    looks_like_codex_failure,
    looks_like_env_failure,
    read_corpus,
    render_analysis_prompt,
    resolve_text_input,
    run_with_preview,
    safe_rmtree,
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
        help="Codex model to use (default: codex-cli via config)",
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
        project_root = infer_project_root(args.paths or [], fallback=os.getcwd())
        args.paths = validate_existing_paths(args.paths or [], project_root=project_root)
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
    model = args.model or get_model_for_role("ask-codex", "codex", "")

    # 2. Render Prompt
    prompt = render_analysis_prompt(
        PromptPayload(
            mode="analysis",
            primary_text=args.question,
            system=args.system,
            corpus="",
            context_paths=tuple(args.paths),
            guidelines=get_coworker_guidelines_text(),
            consensus=get_consensus_summary_text(),
            history=get_recent_history_text(),
            autonomous_context=args.autonomous_context or "",
            use_attached_files=True,
        )
    )

    # 3. Setup Isolated Environment
    env_bundle = build_codex_env("codex")
    
    # 4. Write prompt to a temp file for reliable redirection
    prompt_file = env_bundle.base_dir / "prompt.txt"
    prompt_file.write_text(prompt, encoding="utf-8")

    # 5. Execute Headless Codex
    # We pass the prompt via stdin_text for universal portability
    full_cmd = [args.codex_bin, "exec", "-"]
    if model:
        full_cmd.extend(["--model", model])

    try:
        returncode, out, err, out_head_len, err_head_len = run_with_preview(
            full_cmd,
            env_bundle,
            args.timeout_sec,
            args.preview_lines,
            cwd=str(project_root),
            wait_banner=WAIT_BANNER,
            stdin_text=prompt
        )

        result = build_provider_result(
            "codex",
            returncode,
            out,
            err,
            model=model,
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
            safe_rmtree(env_bundle.base_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
