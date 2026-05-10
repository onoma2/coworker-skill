#!/usr/bin/env python3
"""Run multiple coworker analysis helpers and print a combined bundle.

This is intended as a deterministic orchestration wrapper for brainstorm tasks:
1. run selected coworker analysis (opencode, goose, ollama, gemini)
2. print outputs in a stable format for local review
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

# Bootstrap coworker_lib import
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

try:
    from coworker_lib import (
        WAIT_BANNER,
        CoworkSearch,
        SwarmOrchestrator,
        build_provider_result,
        ensure_cowork_init,
        find_skill_root,
        format_result_section,
        infer_project_root,
        log_session,
        run_with_preview,
    )
except ImportError:
    # Minimal fallbacks for robustness if lib is missing
    WAIT_BANNER = "[wrapper] WAIT FOR WRAPPER TO FINISH."
    def find_skill_root() -> pathlib.Path:
        return pathlib.Path(__file__).resolve().parents[2]
    def build_provider_result(provider: str, returncode: int, stdout: str, stderr: str, **_: object):
        return type("ProviderRunResultFallback", (), {
            "provider": provider,
            "returncode": returncode,
            "stdout": stdout,
            "stderr": stderr,
            "failure_kind": None,
            "ok": returncode == 0,
        })()
    def format_result_section(name: str, rc: int, out: str, err: str, failure_kind: str | None = None) -> str:
        return f"=== {name} ===\n[rc={rc}]\n{out}\n{err}"
    def infer_project_root(paths, fallback=None):
        return pathlib.Path(fallback or os.getcwd())
    def log_session(*args, **kwargs):
        return "none"
    def run_with_preview(*args, **kwargs):
        raise ImportError("coworker_lib.py not found")

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run selected coworker analysis for one question"
    )
    parser.add_argument("--paths", nargs="+", required=True, help="Files to analyze")
    parser.add_argument("--question", required=True, help="One narrow brainstorm question")
    parser.add_argument(
        "--providers",
        nargs="+",
        choices=["opencode", "goose", "ollama", "gemini", "codex"],
        default=["opencode", "goose", "ollama", "gemini"],
        help="Which coworker providers to run",
    )
    parser.add_argument(
        "--max-parallel",
        type=int,
        default=2,
        help="Maximum number of coworker processes to run in parallel",
    )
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
        help="Pass this timeout through to all coworker analysis helpers",
    )
    parser.add_argument(
        "--preview-lines",
        type=int,
        default=10,
        help="Preview up to this many non-empty lines from each coworker before buffering the rest",
    )
    parser.add_argument(
        "--topology",
        choices=["flat", "star", "mesh"],
        default="flat",
        help="Swarm topology: flat=parallel, star=parallel+central synthesis, mesh=sequential rounds",
    )
    parser.add_argument(
        "--master",
        choices=["opencode", "goose", "ollama", "gemini"],
        default=None,
        help="The primary agent initiating the brainstorm (for role resolution)",
    )
    parser.add_argument(
        "--synthesizer",
        choices=["opencode", "goose", "ollama", "gemini", "master"],
        default="master",
        help="Provider to use for star topology synthesis (default: master)",
    )
    parser.add_argument(
        "--mesh-rounds",
        type=int,
        default=1,
        help="Number of rounds for mesh topology",
    )
    parser.add_argument(
        "--use-worktrees",
        action="store_true",
        help="Run each provider in an isolated git worktree (prevents file collisions)",
    )
    parser.add_argument(
        "--auto-swarm",
        action="store_true",
        help="Automatically select the best providers using the leaderboard rankings",
    )
    
    skill_root = find_skill_root()
    main_scripts = skill_root / "coworker-main" / "scripts"

    parser.add_argument(
        "--opencode-helper",
        default=str(main_scripts / "ask-opencode.py"),
        help="Path to the opencode analysis helper",
    )
    parser.add_argument(
        "--goose-helper",
        default=str(main_scripts / "ask-goose.py"),
        help="Path to the goose analysis helper",
    )
    parser.add_argument(
        "--ollama-helper",
        default=str(main_scripts / "ask-ollama.py"),
        help="Path to the ollama analysis helper",
    )
    parser.add_argument(
        "--gemini-helper",
        default=str(main_scripts / "ask-gemini.py"),
        help="Path to the gemini analysis helper",
    )
    args = parser.parse_args()

    helpers = {
        "opencode": pathlib.Path(args.opencode_helper),
        "goose": pathlib.Path(args.goose_helper),
        "ollama": pathlib.Path(args.ollama_helper),
        "gemini": pathlib.Path(args.gemini_helper),
    }
    project_root = infer_project_root(args.paths, fallback=os.getcwd())

    # Perform Autonomous Search once for the entire brainstorm
    autonomous_context = ""
    try:
        search = CoworkSearch(project_root)
        autonomous_context = search.get_relevant_context(args.question)
    except Exception:
        pass

    # Initialize room for all topologies to ensure atomic turn logging
    root = ensure_cowork_init(project_root)
    import datetime
    ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    session_id = f"{ts_str}_brainstorm_{os.getpid()}"
    room_dir = root / ".cowork" / "rooms" / session_id
    room_dir.mkdir(parents=True, exist_ok=True)

    orchestrator = SwarmOrchestrator(
        providers=args.providers,
        topology=args.topology,
        room_dir=room_dir,
        task_scripts=main_scripts,
        timeout_sec=args.timeout_sec,
        preview_lines=args.preview_lines,
        max_parallel=args.max_parallel,
        synthesizer=args.synthesizer,
        rounds=args.mesh_rounds,
        master_provider=args.master,
        use_worktrees=args.use_worktrees,
        auto_swarm=args.auto_swarm,
    )

    raw_results = orchestrator.run(
        instruction=args.question,
        paths=args.paths,
        autonomous_context=autonomous_context,
    )

    results: dict[str, object] = {}
    for name, (rc, out, err) in raw_results.items():
        results[name.upper()] = build_provider_result(
            name.lower(), rc, out, err,
        )

    final_output = []
    for name in ["OPENCODE", "GOOSE", "OLLAMA", "GEMINI"]:
        if name in results:
            result = results[name]
            section = format_result_section(
                name,
                result.returncode,
                result.stdout,
                result.stderr,
                failure_kind=result.failure_kind,
            )
            print(section)
            print()
            final_output.append(section)

    # Automatically log the session to .cowork/history/
    log_session(
        schema="brainstorm",
        transcript="\n\n".join(final_output),
        state={
            "question": args.question,
            "paths": args.paths,
            "providers": args.providers,
            "topology": args.topology,
            "mesh_rounds": args.mesh_rounds if args.topology == "mesh" else None,
            "synthesizer": args.synthesizer if args.topology == "star" else None,
            "results": {
                name: {
                    "rc": result.returncode,
                    "status": "success" if result.ok else "failure",
                    "failure_kind": result.failure_kind,
                    "needs_escalation": getattr(result, "needs_escalation", False),
                }
                for name, result in results.items()
            }
        },
        project_root=project_root,
    )

    if any(not result.ok for result in results.values()):
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
