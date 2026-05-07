#!/usr/bin/env python3
from __future__ import annotations

import os
import pathlib
import re
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from typing import Iterable


WAIT_BANNER = (
    "[wrapper] WAIT FOR WRAPPER TO FINISH. "
    "DO NOT CONTINUE LOCAL ANALYSIS OR IMPLEMENTATION."
)
WAIT_REMINDER_SEC = 20


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

def visible_text(text: str) -> str:
    """Strip ANSI escape sequences and whitespace."""
    return _ANSI_RE.sub("", text).strip()


@dataclass
class EnvBundle:
    env: dict[str, str]
    base_dir: pathlib.Path


def _kill_child(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()


def build_opencode_env(tool_name: str = "opencode") -> EnvBundle:
    env = os.environ.copy()
    base = pathlib.Path(tempfile.mkdtemp(prefix=f"coworker-{tool_name}-"))
    state = base / "state"
    state.mkdir(parents=True, exist_ok=True)
    env["XDG_STATE_HOME"] = str(state)
    return EnvBundle(env=env, base_dir=base)


def build_goose_env(tool_name: str = "goose") -> EnvBundle:
    env = os.environ.copy()
    base = pathlib.Path(tempfile.mkdtemp(prefix=f"coworker-{tool_name}-"))
    state = base / "state"
    data = base / "data"
    state.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    env["XDG_STATE_HOME"] = str(state)
    env["XDG_DATA_HOME"] = str(data)
    return EnvBundle(env=env, base_dir=base)

def build_ollama_env(tool_name: str = "ollama") -> EnvBundle:
    env = os.environ.copy()
    base = pathlib.Path(tempfile.mkdtemp(prefix=f"coworker-{tool_name}-"))
    return EnvBundle(env=env, base_dir=base)

def build_gemini_env(tool_name: str = "gemini") -> EnvBundle:
    env = os.environ.copy()
    base = pathlib.Path(tempfile.mkdtemp(prefix=f"coworker-{tool_name}-"))
    # We leave GEMINI_HOME alone so it picks up the user's API key
    # but we could optionally redirect state if needed. For now, 
    # we just need the base tempdir for cleanup consistency.
    return EnvBundle(env=env, base_dir=base)


def find_project_root() -> pathlib.Path:
    """Search upwards from CWD for the project root (.cowork or .git)."""
    curr = pathlib.Path(os.getcwd()).resolve()
    for parent in [curr] + list(curr.parents):
        if (parent / ".cowork").exists() or (parent / ".git").exists():
            return parent
    return curr


def find_skill_root() -> pathlib.Path:
    """Search upwards from this file to find the root of the skill ecosystem."""
    # Anchored to coworker-main/scripts/coworker_lib.py
    # parents[0] is scripts/, parents[1] is coworker-main/, parents[2] is skills/
    return pathlib.Path(__file__).resolve().parents[2]


def ensure_cowork_init() -> pathlib.Path:
    """Ensure .cowork/ directory and default files exist in the project root."""
    root = find_project_root()
    cowork_dir = root / ".cowork"

    # Only initialize if we are in a proper project (has .git or already has .cowork)
    if not (root / ".git").exists() and not cowork_dir.exists():
        return root

    cowork_dir.mkdir(exist_ok=True)

    config_path = cowork_dir / "config.json"
    if not config_path.exists():
        default_config = {
            "models": {
                "gemini": {"1": "gemini-2.5-pro", "2": "gemini-2.5-flash"},
                "ollama": {"1": "deepseek-v4-flash:cloud", "2": "minimax-m2.7:cloud"},
                "opencode": {"1": "opencode-go/deepseek-v4-flash"}
            },
            "roles": {
                "ask-gemini": 2, "generate-gemini": 1,
                "ask-ollama": 1, "generate-ollama": 2,
                "ask-opencode": 1, "generate-opencode": 1
            }
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(default_config, f, indent=2)

    agents_path = cowork_dir / "AGENTS.md"
    if not agents_path.exists():
        default_agents = (
            "- You are a specialized COWORKER agent.\n"
            "- Your goal is to be BRIEF and provide high-signal output.\n"
        )
        agents_path.write_text(default_agents, encoding="utf-8")

    return root


def get_coworker_guidelines() -> str:
    """Read the optional .cowork/AGENTS.md file and return it wrapped in XML tags."""
    try:
        root = ensure_cowork_init()
        agents_path = root / ".cowork" / "AGENTS.md"

        if not agents_path.exists():
            return ""

        with open(agents_path, "r", encoding="utf-8") as f:
            content = f.read().strip()

        if not content:
            return ""

        return f"<repository_guidelines>\n{content}\n</repository_guidelines>\n\n"
    except Exception:
        return ""


def get_model_for_role(role: str, provider: str, default: str) -> str:
    """Read the .cowork/config.json file (project) or coworker-main/config.json (global) to map a role to a model."""
    try:
        # 1. Check project-local config
        root = ensure_cowork_init()
        config_paths = [root / ".cowork" / "config.json"]
        
        # 2. Check global/skill fallback config
        skill_root = find_skill_root()
        config_paths.append(skill_root / "coworker-main" / "config.json")

        for config_path in config_paths:
            if not config_path.exists():
                continue

            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                
            roles = config.get("roles", {})
            models = config.get("models", {})
            
            provider_models = models.get(provider, {})
            
            if role in roles:
                model_key = str(roles[role])
                if model_key in provider_models:
                    return provider_models[model_key]
                
    except Exception:
        pass
        
    return default


def looks_like_env_failure(stderr: str, extra_needles: Iterable[str] = ()) -> bool:
    hay = stderr.lower()
    needles = (
        "failed to create log file",
        "permissiondenied",
        "operation not permitted",
        "initializing rolling file appender failed",
        *extra_needles,
    )
    return any(needle in hay for needle in needles)


def looks_like_provider_failure(stdout: str, stderr: str) -> bool:
    hay = f"{stdout}\n{stderr}".lower()
    needles = (
        "ran into this error:",
        "request failed:",
        "error sending request for url",
    )
    return any(needle in hay for needle in needles)


def looks_like_ollama_failure(stdout: str, stderr: str) -> bool:
    hay = f"{stdout}\n{stderr}".lower()
    needles = (
        "could not connect to ollama app",
        "model not found",
        "try pulling it first",
        "error:",
    )
    return any(needle in hay for needle in needles)

def looks_like_gemini_failure(stdout: str, stderr: str) -> bool:
    hay = f"{stdout}\n{stderr}".lower()
    needles = (
        "quota exceeded",
        "api key not valid",
        "authentication failed",
        "model not found",
        "429 too many requests",
    )
    return any(needle in hay for needle in needles)


def ensure_binary(bin_name: str) -> str:
    resolved = shutil.which(bin_name)
    if resolved is None:
        raise FileNotFoundError(bin_name)
    return resolved


def resolve_text_input(
    direct_values: Iterable[str | None],
    file_value: str | None,
    *,
    direct_flag: str,
    file_flag: str,
    min_len: int = 8,
) -> str:
    direct_candidates = [value for value in direct_values if value and value.strip()]
    has_direct = bool(direct_candidates)
    has_file = bool(file_value and file_value.strip())
    if len(direct_candidates) > 1:
        raise ValueError(
            f"Provide only one inline source for {direct_flag}; do not combine the flag and positional text."
        )
    if has_direct and has_file:
        raise ValueError(f"Provide only one of {direct_flag} or {file_flag}.")
    if has_file:
        text = pathlib.Path(file_value).read_text(errors="replace")
    elif has_direct:
        text = direct_candidates[0]
    else:
        raise ValueError(f"One of {direct_flag} or {file_flag} is required.")
    stripped = text.strip()
    if len(stripped) < min_len:
        raise ValueError(
            f"{direct_flag} content is too short; provide a more specific prompt."
        )
    return stripped


def validate_existing_paths(paths: Iterable[str], *, flag: str = "--paths") -> list[str]:
    resolved: list[str] = []
    missing: list[str] = []
    for raw in paths:
        path = pathlib.Path(raw)
        if path.exists():
            resolved.append(raw)
        else:
            missing.append(raw)
    if missing:
        raise ValueError(f"{flag} contains missing path(s): {', '.join(missing)}")
    if not resolved:
        raise ValueError(f"{flag} requires at least one existing path.")
    return resolved


def numbered_text(text: str) -> str:
    lines = text.splitlines()
    if not lines:
        return "0001: "
    return "\n".join(f"{idx:04d}: {line}" for idx, line in enumerate(lines, start=1))


def read_corpus(paths: Iterable[str]) -> str:
    docs: list[str] = []
    for raw_path in paths:
        path = pathlib.Path(raw_path)
        try:
            content = path.read_text(errors="replace")
        except Exception as exc:
            docs.append(
                f"<file path='{path}' status='error'>\n"
                f"[read failed: {exc}]\n"
                f"</file>"
            )
            continue
        docs.append(f"<file path='{path}'>\n{numbered_text(content)}\n</file>")
    return "\n\n".join(docs)


def read_reference(path_str: str) -> str:
    path = pathlib.Path(path_str)
    content = path.read_text(errors="replace")
    return f"<reference path='{path}'>\n{content}\n</reference>\n"


def strip_thought_blocks(text: str) -> str:
    if "<think>" not in text or "</think>" not in text:
        return text
    
    parts = []
    current = text
    while "<think>" in current and "</think>" in current:
        start = current.index("<think>")
        end = current.index("</think>") + len("</think>")
        parts.append(current[:start])
        current = current[end:].lstrip("\n")
    parts.append(current)
    return "".join(parts)


def strip_fences(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith("```"):
        return text
    lines = stripped.splitlines()
    if not lines:
        return text
    body = "\n".join(lines[1:])
    if body.endswith("```"):
        body = body[:-3]
    return body.lstrip("\n").rstrip() + "\n"


def extract_sentinel_block(text: str, begin: str, end: str) -> str | None:
    if begin in text and end in text:
        start = text.index(begin) + len(begin)
        finish = text.index(end, start)
        return text[start:finish].lstrip("\n").rstrip() + "\n"
    return None


def format_result_section(name: str, rc: int, out: str, err: str) -> str:
    """Format the results of a coworker run into a structured text block."""
    status = "success" if rc == 0 else "failure"
    parts = [f"=== {name} ===", f"[status={status} exit_code={rc}]"]
    
    out_clean = strip_thought_blocks(out)
    if out_clean.strip():
        parts.append(out_clean.rstrip())
    else:
        parts.append("[no stdout]")
        
    if rc != 0 and err.strip():
        parts.append(f"--- {name} STDERR ---")
        parts.append(err.rstrip())
    return "\n".join(parts)


def run_with_preview(
    cmd: list[str],
    env_bundle: EnvBundle | None,
    timeout_sec: int,
    preview_lines: int,
    *,
    cwd: str | pathlib.Path | None = None,
    print_lock: threading.Lock | None = None,
    wait_banner: str = WAIT_BANNER,
    stdout_preview_label: str | None = None,
    stderr_preview_label: str | None = None,
) -> tuple[int, str, str, int, int]:
    """Execute a command, stream a limited preview to stderr/stdout, and buffer the rest."""
    if print_lock:
        with print_lock:
            print(wait_banner, file=sys.stderr)
    else:
        print(wait_banner, file=sys.stderr)

    proc = subprocess.Popen(
        cmd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env_bundle.env if env_bundle else os.environ.copy(),
        cwd=str(cwd) if cwd else None,
    )
    previous_handlers: dict[int, object] = {}

    def _signal_handler(signum: int, frame: object) -> None:
        _kill_child(proc)
        raise KeyboardInterrupt

    for signum in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[signum] = signal.getsignal(signum)
        signal.signal(signum, _signal_handler)

    try:
        start = time.monotonic()
        out_head: list[str] = []
        err_head: list[str] = []
        selector = selectors.DefaultSelector()
        if proc.stdout is not None:
            selector.register(proc.stdout, selectors.EVENT_READ, "stdout")
        if proc.stderr is not None:
            selector.register(proc.stderr, selectors.EVENT_READ, "stderr")

        shown_lines = 0
        last_reminder = start
        in_think_block = False
        while selector.get_map() and shown_lines < preview_lines:
            remaining = timeout_sec - (time.monotonic() - start)
            if remaining <= 0:
                _kill_child(proc)
                raise subprocess.TimeoutExpired(cmd, timeout_sec)
            now = time.monotonic()
            if now - last_reminder >= WAIT_REMINDER_SEC:
                msg = "[wrapper] still waiting..."
                if print_lock:
                    with print_lock:
                        print(msg, file=sys.stderr)
                else:
                    print(msg, file=sys.stderr)
                last_reminder = now
            events = selector.select(timeout=min(5, remaining))
            if not events:
                break
            for key, _ in events:
                line = key.fileobj.readline()
                if line == "":
                    selector.unregister(key.fileobj)
                    continue
                
                if "<think>" in line:
                    in_think_block = True
                if "</think>" in line:
                    in_think_block = False
                    continue
                    
                if key.data == "stdout":
                    out_head.append(line)
                    stripped_line = line.strip()
                    if stripped_line and not in_think_block and not stripped_line.startswith("import "):
                        label = stdout_preview_label or ""
                        visible = visible_text(line)
                        if visible:
                            if print_lock:
                                with print_lock:
                                    print(f"{label}{visible}", file=sys.stderr)
                            else:
                                if stdout_preview_label is None:
                                    print(line, end="")
                                else:
                                    print(f"{label}{visible}", file=sys.stderr)
                            shown_lines += 1
                else:
                    err_head.append(line)
                    stripped_line = line.strip()
                    if stripped_line:
                        label = stderr_preview_label or ""
                        visible = visible_text(line)
                        if visible:
                            if print_lock:
                                with print_lock:
                                    print(f"{label}{visible}", file=sys.stderr)
                            else:
                                if stderr_preview_label is None:
                                    print(line, end="", file=sys.stderr)
                                else:
                                    print(f"{label}{visible}", file=sys.stderr)
                            shown_lines += 1

        while True:
            wait_chunk = min(
                WAIT_REMINDER_SEC,
                timeout_sec - (time.monotonic() - start),
            )
            if wait_chunk <= 0:
                _kill_child(proc)
                raise subprocess.TimeoutExpired(cmd, timeout_sec)
            try:
                out_rest, err_rest = proc.communicate(timeout=wait_chunk)
                break
            except subprocess.TimeoutExpired:
                msg = "[wrapper] still waiting..."
                if print_lock:
                    with print_lock:
                        print(msg, file=sys.stderr)
                else:
                    print(msg, file=sys.stderr)

        out_prefix = "".join(out_head)
        err_prefix = "".join(err_head)
        return proc.returncode, out_prefix + out_rest, err_prefix + err_rest, len(out_prefix), len(err_prefix)
    except KeyboardInterrupt:
        _kill_child(proc)
        raise
    finally:
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)
        if env_bundle:
            shutil.rmtree(env_bundle.base_dir, ignore_errors=True)
