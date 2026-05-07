#!/usr/bin/env python3
"""Delegate boilerplate generation to `goose run -t`."""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import (
    WAIT_BANNER,
    build_goose_env,
    ensure_binary,
    extract_sentinel_block,
    looks_like_env_failure,
    looks_like_provider_failure,
    read_reference,
    resolve_text_input,
    run_with_preview,
    strip_fences,
)


DEFAULT_SYSTEM = (
    "Generate clean, idiomatic code matching the style of any reference "
    "provided. No explanations and no markdown fences. Output only the file "
    "contents. If the request is underspecified, make the smallest reasonable "
    "implementation."
)


def _build_prompt(spec: str, context: str, target: str) -> str:
    return (
        f"Target path: {target}\n"
        "Generate the file contents for that target path.\n"
        "Do not call tools. Do not write files yourself.\n"
        "Return exactly one block in this format:\n"
        "<<<FILE_CONTENT_BEGIN>>>\n"
        "<file contents here>\n"
        "<<<FILE_CONTENT_END>>>\n\n"
        f"{context}"
        f"Write: {spec}\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Ask goose to generate one file. "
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
    parser.add_argument("--context", help="Optional reference file for style/imports")
    parser.add_argument("--target", required=True, help="Output file path")
    parser.add_argument(
        "--system",
        default=DEFAULT_SYSTEM,
        help="Override the default generation instructions",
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
        "--preview-lines",
        type=int,
        default=10,
        help="Stream up to this many non-empty preview lines from the delegated CLI immediately",
    )
    args = parser.parse_args()

    try:
        args.goose_bin = ensure_binary(args.goose_bin)
    except FileNotFoundError:
        print("[ERROR: goose executable not found]", file=sys.stderr)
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

    context = ""
    if args.context:
        try:
            context = read_reference(args.context)
        except Exception as exc:
            print(f"[ERROR: failed to read context file: {exc}]", file=sys.stderr)
            return 1

    prompt = _build_prompt(args.spec, context, args.target)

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
            wait_banner=WAIT_BANNER,
            stdout_preview_label="[preview stdout] ",
            stderr_preview_label="[preview stderr] ",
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

    if returncode != 0:
        if out[out_head_len:]:
            print(out[out_head_len:].rstrip())
        if err[err_head_len:]:
            if looks_like_env_failure(err):
                print(
                    "[ENVIRONMENT ERROR: goose failed due to local state/log/permission setup. "
                    "Retry this helper with escalated permissions.]",
                    file=sys.stderr,
                )
            print(err[err_head_len:].rstrip(), file=sys.stderr)
        return returncode

    if looks_like_provider_failure(out, err):
        if out[out_head_len:]:
            print(out[out_head_len:].rstrip())
        if err[err_head_len:]:
            print(err[err_head_len:].rstrip(), file=sys.stderr)
        return 1

    content = extract_sentinel_block(out, "<<<FILE_CONTENT_BEGIN>>>", "<<<FILE_CONTENT_END>>>")
    if content is None:
        print(
            "[ERROR: goose did not return a sentinel-wrapped content block.]",
            file=sys.stderr,
        )
        if out[out_head_len:]:
            print(out[out_head_len:].rstrip())
        if err[err_head_len:]:
            print(err[err_head_len:].rstrip(), file=sys.stderr)
        return 1

    if not content or not content.strip():
        print("[ERROR: goose returned empty output]", file=sys.stderr)
        if err:
            print(err.rstrip(), file=sys.stderr)
        return 1

    content = strip_fences(content)
    target = pathlib.Path(args.target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")

    print(f"[wrapper] Wrote {target} ({len(content)} chars)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
content)} chars)", file=sys.stderr)
    if err[err_head_len:]:
        print(err[err_head_len:].rstrip(), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
