#!/usr/bin/env python3
"""Delegate explicit file analysis to `opencode run`.

This keeps the user's original Kimi-style interface:
  - pass explicit paths
  - ask one question
  - get one concise answer back

This wrapper prefers `opencode run --file` attachments so the prompt stays
small and the file set stays explicit. A numbered corpus fallback remains
available via --inline-corpus if the provider's file attachment logic fails.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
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
    build_opencode_env,
    deserialize_prompt_payload,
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
    write_support_file,
)


DEFAULT_SYSTEM = (
    "You are a precise code/document analyst. Read only the provided corpus "
    "and answer the question concisely. Quote file paths and line numbers "
    "when relevant. Output structured bullets, not prose. Keep the answer "
    "under 800 words. If the corpus is insufficient, say so explicitly. "
    "NEVER begin with conversational filler like 'Here is the analysis'. "
    "Start immediately with the first bullet point."
)

DEFAULT_OPENCODE_MODEL = os.environ.get("COWORKER_OPENCODE_MODEL", get_model_for_role("ask-opencode", "opencode", ""))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Ask opencode to read explicit files and answer one question. "
            "Exit codes: 0 success, 1 runtime/provider failure, 124 timeout, "
            "127 missing executable."
        )
    )
    parser.add_argument("--paths", nargs="+", required=True, help="Files to read")
    parser.add_argument(
        "--payload-json",
        help="Base64-encoded PromptPayload override. Mutually exclusive with --question and --question-file.",
    )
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
        "--opencode-bin",
        default="opencode",
        help="Path to the opencode executable",
    )
    parser.add_argument(
        "--dir",
        default=".",
        help="Working directory to pass through to opencode",
    )
    parser.add_argument(
        "--pure",
        action="store_true",
        help="Pass --pure through to opencode (may break some providers)",
    )
    parser.add_argument(
        "--inline-corpus",
        action="store_true",
        help="Inline the file contents into the prompt text instead of using --file attachments",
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
    args = parser.parse_args()

    try:
        args.opencode_bin = ensure_binary(args.opencode_bin)
    except FileNotFoundError:
        print("[ERROR: opencode executable not found]", file=sys.stderr)
        return 127
    try:
        project_root = infer_project_root(args.paths, fallback=os.getcwd())
        args.paths = validate_existing_paths(args.paths, project_root=project_root)
        if args.payload_json:
            if args.question or args.question_text or args.question_file:
                raise ValueError("--payload-json cannot be combined with --question, positional question text, or --question-file")
            payload = deserialize_prompt_payload(args.payload_json)
        else:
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

            payload = PromptPayload(
                mode="analysis",
                primary_text=args.question,
                system=args.system,
                guidelines=get_coworker_guidelines_text(),
                consensus=get_consensus_summary_text(),
                history=get_recent_history_text(),
                autonomous_context=args.autonomous_context or "",
                use_attached_files=not args.inline_corpus,
            )
    except (ValueError, OSError) as exc:
        print(f"[CONFIG ERROR: {exc}]", file=sys.stderr)
        return 2

    env_bundle = build_opencode_env("opencode")
    opencode_dir = args.dir if args.dir != "." else str(project_root)
    cmd = [args.opencode_bin, "run", "--dir", opencode_dir]
    if DEFAULT_OPENCODE_MODEL:
        cmd.extend(["-m", DEFAULT_OPENCODE_MODEL])

    if payload.use_attached_files:
        support_lines = []
        if payload.system.strip():
            support_lines.extend(["System instructions:", payload.system.strip(), ""])
        if payload.guidelines.strip():
            support_lines.extend(["Repository guidelines:", payload.guidelines.strip(), ""])
        if payload.consensus.strip():
            support_lines.extend(["Prior decisions:", payload.consensus.strip(), ""])
        if payload.history.strip():
            support_lines.extend(["Recent history:", payload.history.strip(), ""])
        if payload.autonomous_context.strip():
            support_lines.extend([payload.autonomous_context.strip(), ""])
        support_lines.extend(
            [
                "Question:",
                payload.primary_text.strip(),
                "",
                "Use only the attached files when answering.",
            ]
        )
        support_path = write_support_file(
            env_bundle.base_dir,
            "coworker-opencode-analysis.md",
            "\n".join(support_lines).rstrip() + "\n",
        )
        prompt = (
            "Answer the question using only the attached files. "
            f"Question: {payload.primary_text}"
        )
        for path in args.paths:
            cmd.extend(["--file", path])
        cmd.extend(["--file", str(support_path)])
    else:
        if not payload.corpus:
            payload = replace(payload, corpus=read_corpus(args.paths))
        prompt = render_analysis_prompt(payload)

    if args.pure:
        cmd.append("--pure")
    if payload.use_attached_files:
        cmd.append("--")
    cmd.append(prompt)

    try:
        returncode, out, err, out_head_len, err_head_len = run_with_preview(
            cmd,
            env_bundle=env_bundle,
            timeout_sec=args.timeout_sec,
            preview_lines=args.preview_lines,
            cwd=str(project_root),
            wait_banner=WAIT_BANNER,
            stdout_preview_label="[preview stdout] ",
            stderr_preview_label="[preview stderr] ",
        )
    except subprocess.TimeoutExpired:
        print(
            f"[TIMEOUT ERROR: opencode did not return within {args.timeout_sec} seconds.]",
            file=sys.stderr,
        )
        return 124
    except FileNotFoundError:
        print("[ERROR: opencode executable not found]", file=sys.stderr)
        return 127
    except Exception as exc:
        print(f"[ERROR: failed to execute opencode: {exc}]", file=sys.stderr)
        return 1

    if out[out_head_len:]:
        rest_out = strip_thought_blocks(out[out_head_len:])
        if rest_out.strip():
            print(rest_out.rstrip())
    result = build_provider_result(
        "opencode",
        returncode,
        out,
        err,
        model=DEFAULT_OPENCODE_MODEL,
        stdout_head_len=out_head_len,
        stderr_head_len=err_head_len,
    )
    if not result.ok and err[err_head_len:]:
        if result.needs_escalation:
            print(
                "[ENVIRONMENT ERROR: opencode failed due to local state/log/permission setup. "
                "Retry this helper with escalated permissions.]",
                file=sys.stderr,
            )
        print(err[err_head_len:].rstrip(), file=sys.stderr)
    if not result.ok and result.failure_kind == "provider":
        return 1
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
