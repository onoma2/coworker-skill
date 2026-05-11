#!/usr/bin/env python3
"""Delegate explicit file analysis to `goose run -t`."""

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
    build_goose_env,
    ensure_binary,
    get_consensus_summary_text,
    get_coworker_guidelines_text,
    get_model_for_role,
    get_recent_history_text,
    infer_project_root,
    read_corpus,
    render_analysis_prompt,
    resolve_text_input,
    run_with_preview,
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


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Ask goose to read explicit files and answer one question. "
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
        "--goose-bin",
        default="goose",
        help="Path to the goose executable",
    )
    parser.add_argument(
        "--timeout-sec",
        type=int,
        default=180,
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
    parser.add_argument(
        "--model",
        default=os.environ.get("COWORKER_GOOSE_MODEL", get_model_for_role("ask-goose", "goose", "")),
        help="Goose model to use (default: use provider's own default or .cowork/config.json)",
    )
    args = parser.parse_args()

    try:
        args.goose_bin = ensure_binary(args.goose_bin)
    except FileNotFoundError:
        print("[ERROR: goose executable not found]", file=sys.stderr)
        return 127
    try:
        project_root = infer_project_root(args.paths, fallback=os.getcwd())
        args.paths = validate_existing_paths(args.paths, project_root=project_root)
        args.question = resolve_text_input(
            [args.question, args.question_text],
            args.question_file,
            direct_flag="--question",
            file_flag="--question-file",
        )
        
        # Autonomous Search: search the vault if context wasn't explicitly provided
        if not args.autonomous_context:
            try:
                search = CoworkSearch()
                args.autonomous_context = search.get_relevant_context(args.question)
            except Exception:
                pass

    except (ValueError, OSError) as exc:
        print(f"[CONFIG ERROR: {exc}]", file=sys.stderr)
        return 2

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

    try:
        returncode, out, err, out_head_len, err_head_len = run_with_preview(
            [
                args.goose_bin,
                "run",
                "--no-session",
                "-q",
                "--system",
                args.system,
                "-t",
                prompt,
            ],
            env_bundle=build_goose_env("goose"),
            timeout_sec=args.timeout_sec,
            preview_lines=args.preview_lines,
            cwd=str(project_root),
            wait_banner=WAIT_BANNER,
        )
    except subprocess.TimeoutExpired:
        print(
            f"[TIMEOUT ERROR: goose did not return within {args.timeout_sec} seconds.]",
            file=sys.stderr,
        )
        return 124
    except FileNotFoundError:
        print("[ERROR: goose executable not found]", file=sys.stderr)
        return 127
    except Exception as exc:
        print(f"[ERROR: failed to execute goose: {exc}]", file=sys.stderr)
        return 1

    if out[out_head_len:]:
        rest_out = strip_thought_blocks(out[out_head_len:])
        if rest_out.strip():
            print(rest_out.rstrip())
    result = build_provider_result(
        "goose",
        returncode,
        out,
        err,
        model=args.model,
        stdout_head_len=out_head_len,
        stderr_head_len=err_head_len,
    )
    if not result.ok and err[err_head_len:]:
        if result.needs_escalation:
            print(
                "[ENVIRONMENT ERROR: goose failed due to local state/log/permission setup. "
                "Retry this helper with escalated permissions.]",
                file=sys.stderr,
            )
        print(err[err_head_len:].rstrip(), file=sys.stderr)
    if not result.ok and result.failure_kind == "provider":
        return 1
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
