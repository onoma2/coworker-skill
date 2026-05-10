#!/usr/bin/env python3
"""Delegate boilerplate generation to `opencode run`."""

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
    build_opencode_env,
    ensure_binary,
    extract_sentinel_block,
    get_consensus_summary_text,
    get_coworker_guidelines_text,
    get_model_for_role,
    get_recent_history_text,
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

DEFAULT_OPENCODE_MODEL = os.environ.get("COWORKER_OPENCODE_MODEL", get_model_for_role("task-opencode", "opencode", "opencode-go/deepseek-v4-flash"))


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

    corpus = ""
    if paths:
        try:
            paths = validate_existing_paths(paths)
            corpus = read_corpus(paths)
        except Exception as exc:
            print(f"[ERROR: failed to read context files: {exc}]", file=sys.stderr)
            return 1

    prompt = render_generation_prompt(
        PromptPayload(
            mode="generation",
            primary_text=args.spec,
            system=args.system,
            corpus=corpus,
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
        cmd = [args.opencode_bin, "run", "-m", DEFAULT_OPENCODE_MODEL, "--dir", args.dir]
        support_lines = []
        if args.system.strip():
            support_lines.extend(["System instructions:", args.system.strip(), ""])
        if get_coworker_guidelines_text().strip():
            support_lines.extend(["Repository guidelines:", get_coworker_guidelines_text().strip(), ""])
        if get_consensus_summary_text().strip():
            support_lines.extend(["Prior decisions:", get_consensus_summary_text().strip(), ""])
        if get_recent_history_text().strip():
            support_lines.extend(["Recent history:", get_recent_history_text().strip(), ""])
        if args.autonomous_context:
            support_lines.extend([args.autonomous_context.strip(), ""])
        
        if corpus:
            support_lines.extend(["Context Files:", corpus, ""])
            
        support_lines.extend(
            [
                f"Target path: {args.target}",
                "Generate the file contents for that target path.",
                "Do not call tools. Do not write files yourself.",
                "Return exactly one block in this format:",
                "<<<FILE_CONTENT_BEGIN>>>",
                "<file contents here>",
                "<<<FILE_CONTENT_END>>>",
                "",
                "Write:",
                args.spec.strip(),
            ]
        )
        support_path = write_support_file(
            env_bundle.base_dir,
            "coworker-opencode-task.md",
            "\n".join(support_lines).rstrip() + "\n",
        )
        if args.context:
            cmd.extend(["--file", args.context])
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

    content = extract_sentinel_block(out, "<<<FILE_CONTENT_BEGIN>>>", "<<<FILE_CONTENT_END>>>")
    if content is None:
        # Fallback: try standard markdown fences if sentinel fails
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
        safe_file_write(target, content)
        print(f"[wrapper] Wrote {target} ({len(content)} chars)", file=sys.stderr)
    except StaleFileError as exc:
        print(f"[ERROR: {exc}]", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
