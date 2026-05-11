#!/usr/bin/env python3
"""Delegate boilerplate generation to `opencode run`."""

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
    build_opencode_env,
    ensure_binary,
    extract_sentinel_block,
    get_consensus_summary_text,
    get_coworker_guidelines_text,
    get_model_for_role,
    get_recent_history_text,
    infer_project_root,
    looks_like_env_failure,
    read_corpus,
    render_generation_prompt,
    resolve_text_input,
    run_with_preview,
    safe_file_write,
    StaleFileError,
    strip_fences,
    validate_existing_paths,
    write_support_file,
)


DEFAULT_SYSTEM = (
    "Generate clean, idiomatic code matching the style of any reference "
    "provided. No explanations and no markdown fences. Output only the file "
    "contents. If the request is underspecified, make the smallest reasonable "
    "implementation. NEVER include explanations, apologies, or conversational "
    "filler before or after the sentinel block."
)

DEFAULT_OPENCODE_MODEL = os.environ.get("COWORKER_OPENCODE_MODEL", get_model_for_role("task-opencode", "opencode", ""))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Ask opencode to generate one file. "
            "Exit codes: 0 success, 1 runtime/provider failure, 124 timeout, "
            "127 missing executable."
        )
    )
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
    parser.add_argument(
        "--autonomous-context",
        help="Extra context from technical memory to ground the generation",
    )
    args = parser.parse_args()

    # Integrity Sentinel: Ensure a session is active for safe_file_write
    session_id = os.environ.get("COWORK_SESSION_ID") or f"task-opencode-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}"

    with activate_session(session_id):
        try:
            args.opencode_bin = ensure_binary(args.opencode_bin)
        except FileNotFoundError:
            print("[ERROR: opencode executable not found]", file=sys.stderr)
            return 127
        try:
            args.spec = resolve_text_input(
                [args.spec, args.spec_text],
                args.spec_file,
                direct_flag="--spec",
                file_flag="--spec-file",
            )
        except (ValueError, OSError) as exc:
            print(f"[CONFIG ERROR: {exc}]", file=sys.stderr)
            return 2

        # Autonomous Search: search the vault if context wasn't explicitly provided
        if not args.autonomous_context:
            try:
                search = CoworkSearch()
                args.autonomous_context = search.get_relevant_context(args.spec)
            except Exception:
                pass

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
                use_attached_files=True,
            )
        )

        env_bundle = build_opencode_env("opencode")

        try:
            opencode_dir = args.dir if args.dir != "." else str(project_root)
            cmd = [args.opencode_bin, "run", "--dir", opencode_dir]
            if DEFAULT_OPENCODE_MODEL:
                cmd.extend(["-m", DEFAULT_OPENCODE_MODEL])
            
            # Use the unified prompt logic for the support file
            support_path = write_support_file(
                env_bundle.base_dir,
                "coworker-opencode-task.md",
                prompt,
            )
            for path in paths:
                cmd.extend(["--file", path])
            cmd.extend(["--file", str(support_path)])
            cmd.append("--")
            cmd.append(
                "Generate the requested file using only the attached files. "
                f"Request: {args.spec}"
            )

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

        if returncode != 0:
            if out[out_head_len:]:
                print(out[out_head_len:].rstrip())
            if err[err_head_len:]:
                if looks_like_env_failure(err):
                    print(
                        "[ENVIRONMENT ERROR: opencode failed due to local state/log/permission setup. "
                        "Retry this helper with escalated permissions.]",
                        file=sys.stderr,
                    )
                print(err[err_head_len:].rstrip(), file=sys.stderr)
            return returncode

        # 6. XML Schema Validation
        validator = XMLSchemaValidator(required_tags=["verification_command"])
        if not validator.validate(out):
            print("\x1b[31m[COMPLIANCE ERROR: Missing mandatory XML tags (like <verification_command>)]\x1b[0m", file=sys.stderr)
            print("The model failed to follow the required schema. Re-run or refine the prompt.", file=sys.stderr)
            return 1

        content = extract_sentinel_block(out, "<<<FILE_CONTENT_BEGIN>>>", "<<<FILE_CONTENT_END>>>")
        if content is None:
            content = strip_fences(out)
            if not content.strip():
                 print(
                    "[ERROR: opencode did not return a sentinel-wrapped content block and fallback failed.]",
                    file=sys.stderr,
                )
                 if out[out_head_len:]:
                     print(out[out_head_len:].rstrip())
                 if err[err_head_len:]:
                     print(err[err_head_len:].rstrip(), file=sys.stderr)
                 return 1
            else:
                print("[WARNING: opencode missed sentinel block. Used fallback markdown strip.]", file=sys.stderr)

        if not content or not content.strip():
            print("[ERROR: opencode returned empty output]", file=sys.stderr)
            if err[err_head_len:]:
                print(err[err_head_len:].rstrip(), file=sys.stderr)
            return 1

        content = strip_fences(content)
        target = pathlib.Path(args.target)
        
        try:
            safe_file_write(target, content, project_root=project_root)
            print(f"[wrapper] Wrote {target} ({len(content)} chars)", file=sys.stderr)
        except StaleFileError as exc:
            print(f"[ERROR: {exc}]", file=sys.stderr)
            return 1

        return 0


if __name__ == "__main__":
    raise SystemExit(main())
