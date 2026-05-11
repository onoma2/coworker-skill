#!/usr/bin/env python3
"""Delegate boilerplate generation to `codex exec`."""

from __future__ import annotations

import argparse
import datetime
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
    XMLSchemaValidator,
    activate_session,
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
    render_generation_prompt,
    resolve_text_input,
    run_with_preview,
    safe_file_write,
    safe_rmtree,
    StaleFileError,
    strip_fences,
    validate_existing_paths,
)


DEFAULT_SYSTEM = (
    "Generate clean, idiomatic code matching the style of any reference "
    "provided. No explanations and no markdown fences. Output only the file "
    "contents. If the request is underspecified, make the smallest reasonable "
    "implementation. NEVER include explanations, apologies, or conversational "
    "filler before or after the code block. Use <verification_command> tags "
    "to provide a command that verifies the generated code."
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate boilerplate using Codex")
    parser.add_argument("--spec", help="What to write")
    parser.add_argument(
        "--spec-file",
        help="Read the spec text from a file instead of --spec",
    )
    parser.add_argument(
        "spec_text",
        nargs="?",
        help="Positional fallback for the spec text when --spec is omitted",
    )
    parser.add_argument("--paths", nargs="*", help="Optional reference files for style/imports")
    parser.add_argument("--context", help="Alias for the first path (for compatibility)")
    parser.add_argument("--target", required=True, help="Output file path")
    parser.add_argument(
        "--system",
        default=DEFAULT_SYSTEM,
        help="Override the default generation instructions",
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
        help="Extra context from technical memory to ground the generation",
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

    # Integrity Sentinel: Ensure a session is active for safe_file_write
    session_id = os.environ.get("COWORK_SESSION_ID") or f"task-codex-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}"

    with activate_session(session_id):
        try:
            args.codex_bin = ensure_binary(args.codex_bin)
        except FileNotFoundError:
            print(f"[ENVIRONMENT ERROR: {args.codex_bin} not found on PATH]", file=sys.stderr)
            return 127

        try:
            args.spec = resolve_text_input(
                [args.spec, args.spec_text],
                args.spec_file,
                direct_flag="--spec",
                file_flag="--spec-file",
            )
            
            # Autonomous Search
            if not args.autonomous_context:
                try:
                    search = CoworkSearch()
                    args.autonomous_context = search.get_relevant_context(args.spec)
                except Exception:
                    pass

        except (ValueError, OSError) as exc:
            print(f"[CONFIG ERROR: {exc}]", file=sys.stderr)
            return 2

        # Unify context/paths
        paths = args.paths or []
        if args.context and args.context not in paths:
            paths.insert(0, args.context)
        project_root = infer_project_root([*paths, args.target], fallback=os.getcwd())

        if paths:
            try:
                paths = validate_existing_paths(paths, project_root=project_root)
            except Exception as exc:
                print(f"[ERROR: failed to validate context paths: {exc}]", file=sys.stderr)
                return 1

        # 1. Resolve Model
        model = args.model or get_model_for_role("task-codex", "codex", "")

        # 2. Render Prompt
        prompt = render_generation_prompt(
            PromptPayload(
                mode="generation",
                primary_text=args.spec,
                system=args.system,
                corpus="",
                context_paths=tuple(paths),
                target=args.target,
                guidelines=get_coworker_guidelines_text(),
                consensus=get_consensus_summary_text(),
                history=get_recent_history_text(),
                autonomous_context=args.autonomous_context or "",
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

            if not result.ok:
                if result.failure_kind == "environment":
                    print(f"[ENVIRONMENT ERROR: {err[:err_head_len].strip()}]", file=sys.stderr)
                elif result.failure_kind == "provider":
                    print(f"[PROVIDER ERROR: {err[:err_head_len].strip()}]", file=sys.stderr)
                else:
                    print(f"[RUNTIME ERROR: exit code {returncode}]", file=sys.stderr)
                    if err[err_head_len:]:
                        print(err[err_head_len:].rstrip(), file=sys.stderr)
                return returncode

            # 6. XML Schema Validation
            validator = XMLSchemaValidator(required_tags=["verification_command"])
            if not validator.validate(result.stdout):
                print("\x1b[31m[COMPLIANCE ERROR: Missing mandatory XML tags (like <verification_command>)]\x1b[0m", file=sys.stderr)
                print("The model failed to follow the required schema. Re-run or refine the prompt.", file=sys.stderr)
                return 1

            content = strip_fences(result.stdout)
            target = pathlib.Path(args.target)
            
            try:
                safe_file_write(target, content, project_root=project_root)
                print(f"[wrapper] Wrote {target} ({len(content)} chars)", file=sys.stderr)
            except StaleFileError as exc:
                print(f"[ERROR: {exc}]", file=sys.stderr)
                return 1

            if err[err_head_len:]:
                print(err[err_head_len:].rstrip(), file=sys.stderr)
            return 0

        finally:
            if env_bundle:
                safe_rmtree(env_bundle.base_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
