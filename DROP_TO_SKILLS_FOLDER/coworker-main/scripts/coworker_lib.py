#!/usr/bin/env python3
from __future__ import annotations

import base64
import contextlib
import datetime
import functools
import hashlib
import json
import os
import pathlib
import re
import selectors
import shutil
import signal
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import yaml
from collections import Counter, defaultdict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, dataclass, field

from typing import Any, Callable, Iterable


WAIT_BANNER = (
    "[wrapper] WAIT FOR WRAPPER TO FINISH. "
    "DO NOT CONTINUE LOCAL ANALYSIS OR IMPLEMENTATION."
)
WAIT_REMINDER_SEC = 20


class SessionEnforcementError(Exception):
    """Raised when a critical library function is called without an active session."""
    pass


_SESSION_STATE = threading.local()


@contextlib.contextmanager
def activate_session(session_id: str):
    """Context manager to set the active session ID for the current thread."""
    previous = getattr(_SESSION_STATE, "active_session_id", None)
    _SESSION_STATE.active_session_id = session_id
    # Also set in environment for subprocesses
    old_env = os.environ.get("COWORK_SESSION_ID")
    os.environ["COWORK_SESSION_ID"] = session_id
    try:
        yield
    finally:
        _SESSION_STATE.active_session_id = previous
        if old_env is None:
            os.environ.pop("COWORK_SESSION_ID", None)
        else:
            os.environ["COWORK_SESSION_ID"] = old_env


def get_active_session_id() -> str | None:
    """Return the active session ID from thread-local state or environment."""
    return getattr(_SESSION_STATE, "active_session_id", None) or os.environ.get("COWORK_SESSION_ID")


def is_easy_mode() -> bool:
    """Return True if COWORKER_RIGOR is set to 'easy'."""
    return os.environ.get("COWORKER_RIGOR") == "easy"


def detect_mode(prompt: str) -> str:
    """Heuristically determine if a prompt is an 'ask' (analysis) or 'task' (edit)."""
    task_verbs = {
        "write", "create", "add", "edit", "change", "rename", "refactor", 
        "fix", "remove", "update", "implement", "generate", "delete"
    }
    # Lowercase and split into words
    words = set(re.findall(r"\w+", prompt.lower()))
    if words.intersection(task_verbs):
        return "task"
    return "ask"


def render_stateless_prompt(prompt: str, context_paths: list[str] | None = None) -> str:
    """Build a minimal grounded prompt for Ultra-Easy Mode, bypassing the vault."""
    parts = []
    
    # 1. Gather Context
    corpus = ""
    paths = context_paths or []
    
    if not paths:
        # Heuristic: Auto-attach nearby bootstrap files if no paths specified
        for fallback in ["README.md", "AGENTS.md", "AGENTS-coworker.md"]:
            if pathlib.Path(fallback).exists():
                paths.append(fallback)
    
    if paths:
        try:
            corpus = read_corpus(paths)
        except Exception:
            pass

    if corpus:
        parts.append(f"Context files provided:\n{corpus}")
        
    parts.append(f"User Request: {prompt}")
    
    return "\n\n".join(parts)


def enforce_vault(func):
    """Decorator to ensure a function is only called within an active session."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if is_easy_mode():
            return func(*args, **kwargs)
            
        session_id = get_active_session_id()
        if not session_id:
            raise SessionEnforcementError(
                f"Active session required for '{func.__name__}'. "
                "Ensure you are calling this from within a logged coworker session or an 'activate_session' context."
            )
        return func(*args, **kwargs)
    return wrapper


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_STRUCTURED_TAG_RE = re.compile(
    r"</?(repository_guidelines|consensus_ledger|recent_history|previous_session|product_vision)(?: [^>]*)?>",
    re.IGNORECASE,
)
_PROVIDER_ENV_NEEDLES: dict[str, tuple[str, ...]] = {
    "opencode": ("wal_checkpoint",),
    "codex": ("config.toml", "execpolicy"),
}


def check_recursion_guard():
    level = int(os.environ.get("COWORKER_LEVEL", "0"))
    if level > 1:
        print("[FATAL ERROR: Self-Recursion Loop Detected. Agent is trying to call itself.]", file=sys.stderr)
        sys.exit(1)

class LeaderboardEngine:
    """Programmatic access to fact-based model benchmarks (LMArena)."""
    
    LMARENA_URL = "https://raw.githubusercontent.com/fboulnois/llm-leaderboard-csv/main/csv/lmarena_text.csv"

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)
        self.cache_path = pathlib.Path.home() / ".gemini" / "leaderboard.json"
        self._benchmarks: list[dict] = []
        self._load_cache()

    def get_model_score(self, model_name: str) -> int:
        """Return the Elo score for a model name, or 1000 if unknown."""
        c_name = self.canonicalize(model_name)
        for b in self._benchmarks:
            if b["canonical"] == c_name:
                return b["score"]
        return 1000 # Baseline for unknown/weak models

    def get_best_models(self, provider_models: dict[str, list[str]], limit: int = 2) -> list[tuple[str, str, int]]:
        """Find the top-ranked models across providers, prioritizing diversity."""
        ranked = []
        for provider, models in provider_models.items():
            for m in models:
                score = self.get_model_score(m)
                ranked.append((provider, m, score))
        
        ranked.sort(key=lambda x: x[2], reverse=True)
        return ranked[:limit]

    def canonicalize(self, name: str) -> str:
        """Normalize model name for matching."""
        name = name.lower()
        # Remove common provider prefixes and suffixes
        name = re.sub(r"^(opencode-go/|byteplus-plan/|ollama/|opencode/)", "", name)
        name = name.replace(":cloud", "").replace("-latest", "").replace("-preview", "")
        # Remove dates (e.g. -20250101)
        name = re.sub(r"-\d{8}", "", name)
        name = re.sub(r"-\d{4}", "", name)
        # Remove special chars
        name = re.sub(r"[^a-z0-9]", "", name)
        return name

    def refresh_benchmarks(self) -> bool:
        """Download and cache the latest benchmarks."""
        try:
            with urllib.request.urlopen(self.LMARENA_URL, timeout=10) as response:
                content = response.read().decode("utf-8")
            
            import csv
            reader = csv.DictReader(content.splitlines())
            self._benchmarks = []
            for row in reader:
                try:
                    self._benchmarks.append({
                        "model": row["model"],
                        "score": int(row["arena_score"]),
                        "canonical": self.canonicalize(row["model"])
                    })
                except (KeyError, ValueError):
                    continue
            
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.cache_path, "w", encoding="utf-8") as f:
                json.dump(self._benchmarks, f, indent=2)
            return True
        except Exception:
            return False

    def _load_cache(self):
        """Load benchmarks from local disk if available."""
        if self.cache_path.exists():
            try:
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    self._benchmarks = json.load(f)
            except Exception:
                self._benchmarks = []
        
        if not self._benchmarks:
            # Attempt one-time fetch if cache is empty
            self.refresh_benchmarks()

    def discover_local_models(self) -> dict[str, list[str]]:
        """Query installed providers for their available models."""
        # For cloud providers, we use hardcoded relevant models
        discovery = {
            "gemini": ["gemini-3.1-pro", "gemini-3.1-flash", "gemini-2.5-pro", "gemini-2.5-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
            "codex": ["o3", "o1", "o1-mini", "gpt-4o", "gpt-4-turbo", "gpt-4"],
            "goose": ["default"]
        }
        
        # Helper for Ollama
        if shutil.which("ollama"):
            try:
                res = subprocess.run(["ollama", "list"], capture_output=True, text=True, check=True)
                lines = res.stdout.strip().splitlines()
                discovery["ollama"] = [line.split()[0] for line in lines[1:] if ":cloud" in line]
            except Exception: pass

        # Helper for Opencode
        if shutil.which("opencode"):
            try:
                res = subprocess.run(["opencode", "models"], capture_output=True, text=True, check=True)
                discovery["opencode"] = [line.strip() for line in res.stdout.strip().splitlines() if line.strip().startswith("opencode-go/")]
            except Exception: pass
            
        return discovery



def visible_text(text: str) -> str:
    return _ANSI_RE.sub("", text).strip()


def normalize_path_to_posix(path: str | pathlib.Path) -> str:
    """Ensure a path string uses forward slashes, regardless of origin OS."""
    if isinstance(path, pathlib.Path):
        return path.as_posix()
    # Handle raw strings by converting to PureWindowsPath first if it looks like one,
    # or just PurePath and then as_posix.
    return pathlib.PurePath(str(path).replace("\\", "/")).as_posix()


def get_subprocess_platform_flags() -> dict[str, Any]:
    """Return platform-specific flags for subprocess.Popen."""
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"preexec_fn": os.setsid}


def get_shell_command(cmd: str) -> list[str]:
    """Wrap a command string in the platform's default shell."""
    if os.name == "nt":
        # Check for bash (Git Bash) first as it handles pipes/redirects better
        bash_path = shutil.which("bash")
        if bash_path:
            return [bash_path, "-c", cmd]
        return ["cmd.exe", "/c", cmd]
    return ["bash", "-c", cmd]


def kill_process_group(proc: subprocess.Popen) -> None:
    """Platform-aware process group termination."""
    if proc.poll() is not None:
        return
        
    try:
        if os.name == "nt":
            # On Windows, we send CTRL_BREAK_EVENT to the process group.
            # Requires CREATE_NEW_PROCESS_GROUP flag during Popen.
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            # On POSIX, use os.killpg if we used os.setsid.
            pgid = os.getpgid(proc.pid)
            os.killpg(pgid, signal.SIGTERM)
    except Exception:
        # Fallback to single process kill
        try:
            proc.terminate()
        except Exception:
            pass


def safe_rmtree(path: str | pathlib.Path, ignore_errors: bool = False) -> None:
    """Robustly delete a directory tree, handling readonly files and Windows junctions."""
    def _onerror(func, p, exc_info):
        # If the failure is due to readonly, chmod and retry
        if not os.access(p, os.W_OK):
            os.chmod(p, stat.S_IWUSR)
            func(p)
        elif not ignore_errors:
            raise

    if not pathlib.Path(path).exists():
        return

    try:
        shutil.rmtree(path, onerror=_onerror if not ignore_errors else None, ignore_errors=ignore_errors)
    except Exception:
        if not ignore_errors:
            raise


def strip_known_structured_tags(text: str) -> str:
    return _STRUCTURED_TAG_RE.sub("", text)


@dataclass
class EnvBundle:
    env: dict[str, str]
    base_dir: pathlib.Path


@dataclass(frozen=True)
class ProviderRunResult:
    provider: str
    returncode: int
    stdout: str
    stderr: str
    model: str | None = None
    elo_score: int | None = None
    stdout_head_len: int = 0
    stderr_head_len: int = 0
    status: str = "success"
    failure_kind: str | None = None
    needs_escalation: bool = False

    @property
    def ok(self) -> bool:
        return self.status == "success"


@dataclass(frozen=True)
class PromptPayload:
    mode: str
    primary_text: str
    system: str = ""
    corpus: str = ""
    context: str = ""
    target: str = ""
    guidelines: str = ""
    consensus: str = ""
    history: str = ""
    vision: str = ""
    autonomous_context: str = ""
    use_attached_files: bool = False
    context_paths: tuple[str, ...] = ()


class CoworkBackgroundPool:
    _instance: "CoworkBackgroundPool | None" = None
    _instance_lock = threading.Lock()

    def __new__(cls, max_workers: int = 2, thread_name_prefix: str = "cowork-bg") -> "CoworkBackgroundPool":
        if cls._instance is not None:
            return cls._instance
        with cls._instance_lock:
            if cls._instance is None:
                instance = super().__new__(cls)
                instance._init_singleton(max_workers=max_workers, thread_name_prefix=thread_name_prefix)
                cls._instance = instance
        return cls._instance

    def _init_singleton(self, max_workers: int, thread_name_prefix: str) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix=thread_name_prefix,
        )
        self._shutdown = False
        self._state_lock = threading.Lock()

    @classmethod
    def get(cls, max_workers: int = 2, thread_name_prefix: str = "cowork-bg") -> "CoworkBackgroundPool":
        return cls(max_workers=max_workers, thread_name_prefix=thread_name_prefix)

    def submit(self, fn: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Future:
        with self._state_lock:
            if self._shutdown:
                raise RuntimeError("CoworkBackgroundPool has been shut down")
            return self._executor.submit(fn, *args, **kwargs)

    def shutdown(self, wait: bool = True, cancel_futures: bool = False) -> None:
        with self._state_lock:
            if self._shutdown:
                return
            self._shutdown = True
            executor = self._executor
        executor.shutdown(wait=wait, cancel_futures=cancel_futures)


class TokenBudgetManager:
    """Manages token-aware truncation using character-based heuristics."""

    def __init__(self, token_limit: int = 8000, char_per_token: int = 4):
        self.token_limit = token_limit
        self.char_per_token = char_per_token
        self.char_limit = token_limit * char_per_token

    def is_within_budget(self, text: str) -> bool:
        """Check if the text is within the character-based token budget."""
        return len(text) <= self.char_limit

    def truncate_blocks(self, blocks: list[dict[str, str]]) -> str:
        """Truncate blocks based on priority (HIGH vs LOW)."""
        # 1. Separate by priority
        high = [b for b in blocks if b.get("priority") == "HIGH"]
        low = [b for b in blocks if b.get("priority") != "HIGH"]

        # 2. Build result starting with HIGH priority
        result_parts = []
        current_len = 0
        
        for b in high:
            text = b["text"]
            if current_len + len(text) <= self.char_limit:
                result_parts.append(text)
                current_len += len(text)
            else:
                # Even high priority gets truncated if it exceeds total budget
                remaining = self.char_limit - current_len
                if remaining > 100:
                    result_parts.append(text[:remaining] + "\n... [TRUNCATED] ...")
                break

        # 3. Add LOW priority if budget remains
        for b in low:
            if current_len >= self.char_limit:
                break
            text = b["text"]
            remaining = self.char_limit - current_len
            if remaining <= 10:
                break
            
            if len(text) <= remaining:
                result_parts.append(text)
                current_len += len(text)
            else:
                result_parts.append(text[:remaining-20] + "\n... [TRUNCATED] ...")
                current_len = self.char_limit

        return "\n\n".join(result_parts)

    def truncate_turns(self, text: str) -> str:
        """Truncate XML <turn> blocks from the bottom, preserving newest turns."""
        if self.is_within_budget(text):
            return text

        # Simple regex-based turn splitting
        # Pattern matches <turn ...> ... </turn>
        turn_pattern = re.compile(r"(<turn.*?>.*?</turn>)", re.DOTALL)
        turns = turn_pattern.findall(text)
        
        if not turns:
            return text[:self.char_limit] + "\n... [TRUNCATED] ..."

        # Take turns from the end until budget is reached
        selected_turns = []
        current_len = 0
        
        for turn in reversed(turns):
            if current_len + len(turn) + 2 > self.char_limit:
                break
            selected_turns.append(turn)
            current_len += len(turn) + 2
            
        if not selected_turns:
            # Fallback for massive single turns
            return turns[-1][:self.char_limit] + "\n... [TRUNCATED] ..."
            
        return "\n\n".join(reversed(selected_turns))


class ConsensusMerger:
    """Handles high-rigor merging of foreign consensus ledgers."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)
        self.ledger_path = self.root / ".cowork" / "consensus.jsonl"
        self.dag = CoworkConsensus(self.root)
        config = load_config(self.root)
        self.local_repo_id = str(config.get("repo_id", "local"))

    def merge_foreign_ledger(self, foreign_ledger_path: pathlib.Path) -> dict[str, int]:
        """Import entries from a foreign ledger, verifying integrity and causality."""
        if not foreign_ledger_path.exists():
            return {"error": "Foreign ledger not found."}

        stats = {"imported": 0, "quarantined": 0, "skipped": 0, "conflicts": 0}
        
        # 1. Load and Pre-filter foreign entries
        foreign_entries = []
        with open(foreign_ledger_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                    # Sync Storm Prevention: ignore our own entries returning to us
                    if entry.get("origin_repo") == self.local_repo_id:
                        stats["skipped"] += 1
                        continue
                    foreign_entries.append(entry)
                except Exception:
                    continue

        # 2. Iterative Merge Pass
        # We may need multiple passes if entries in the foreign ledger depend on each other
        added_in_pass = True
        local_hashes = set(self.dag._nodes.keys())
        
        while added_in_pass:
            added_in_pass = False
            remaining_entries = []
            
            for entry in foreign_entries:
                ehash = entry.get("entry_hash")
                if not ehash:
                    stats["skipped"] += 1
                    continue
                
                if ehash in local_hashes:
                    stats["skipped"] += 1
                    continue
                
                # A. Verify Integrity (Merkle Check)
                if compute_merkle_hash(entry) != ehash:
                    stats["quarantined"] += 1
                    continue
                
                # B. Verify Causality (Parent Check)
                parents = entry.get("parent_hashes", [])
                if not all(phash in local_hashes for phash in parents):
                    remaining_entries.append(entry)
                    continue
                
                # C. Conflict Detection (Split-Brain)
                decision_id = entry["id"]
                if decision_id in self.dag._id_to_hashes:
                    # Is this a fork or a valid evolution?
                    # If it doesn't supersede existing local terminal hashes for this ID, it's a conflict
                    local_terminals = [h for h in self.dag._id_to_hashes[decision_id] if h not in self.dag._superseded_hashes]
                    if not any(lh in entry.get("parent_hashes", []) for lh in local_terminals):
                        stats["conflicts"] += 1
                        # We still import it, but it remains a terminal fork (CoworkConsensus handles this)
                
                # D. Persist to local ledger
                with open(self.ledger_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry) + "\n")
                
                local_hashes.add(ehash)
                stats["imported"] += 1
                added_in_pass = True
                
            foreign_entries = remaining_entries

        stats["quarantined"] += len(foreign_entries) # Anything with unresolvable parents
        
        if stats["imported"] > 0:
            # Rebuild indices and graph
            self.dag = CoworkConsensus(self.root)
            _rebuild_consensus_index(self.root)
            _rebuild_vault_index(self.root)
            
        return stats


def fetch_remote_ledger(remote_url: str, branch: str = "main") -> pathlib.Path:
    """Fetch the consensus ledger from a remote git repository into a temporary file."""
    temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="cowork-remote-"))
    try:
        # Shallow fetch the remote branch
        subprocess.run(
            ["git", "fetch", "--depth=1", remote_url, branch],
            cwd=temp_dir.parent, # Run outside any repo
            check=True, capture_output=True
        )
        # Extract the consensus.jsonl file from the FETCH_HEAD
        ledger_content = subprocess.run(
            ["git", "show", "FETCH_HEAD:.cowork/consensus.jsonl"],
            cwd=temp_dir.parent, check=True, capture_output=True, text=True
        ).stdout
        
        ledger_path = temp_dir / "consensus.jsonl"
        ledger_path.write_text(ledger_content, encoding="utf-8")
        return ledger_path
    except Exception as e:
        safe_rmtree(temp_dir, ignore_errors=True)
        raise RuntimeError(f"Failed to fetch remote ledger from {remote_url}: {e}")


class CoworkWatcher:
    def __init__(
        self,
        vault_dir: str | pathlib.Path,
        rebuild_fn: Callable[[], Any],
        *,
        poll_interval: float = 1.0,
        debounce_seconds: float = 2.0,
        background_pool: CoworkBackgroundPool | None = None,
    ) -> None:
        self.vault_dir = pathlib.Path(vault_dir)
        self._rebuild_fn = rebuild_fn
        self._poll_interval = poll_interval
        self._debounce_seconds = debounce_seconds
        self._background_pool = background_pool or CoworkBackgroundPool.get()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._snapshot: dict[str, tuple[int, int]] = {}
        self._pending_change_at: float | None = None
        self._last_rebuild_at = 0.0
        self._rebuild_future: Future | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._snapshot = self._scan()
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                name="cowork-watcher",
                daemon=True,
            )
            self._thread.start()

    def stop(self, timeout: float | None = None) -> None:
        self._stop_event.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=timeout)

    def _run(self) -> None:
        while not self._stop_event.wait(self._poll_interval):
            current = self._scan()
            now = time.monotonic()

            if current != self._snapshot:
                self._snapshot = current
                self._pending_change_at = now

            if self._pending_change_at is None:
                continue
            if now - self._pending_change_at < self._debounce_seconds:
                continue
            if now - self._last_rebuild_at < self._debounce_seconds:
                continue
            if self._rebuild_future is not None and not self._rebuild_future.done():
                continue

            self._pending_change_at = None
            self._last_rebuild_at = now
            self._rebuild_future = self._background_pool.submit(self._safe_rebuild)

    def _safe_rebuild(self) -> None:
        try:
            self._rebuild_fn()
        finally:
            with self._lock:
                self._snapshot = self._scan()

    def _scan(self) -> dict[str, tuple[int, int]]:
        snapshot: dict[str, tuple[int, int]] = {}
        if not self.vault_dir.exists():
            return snapshot

        for path in self.vault_dir.rglob("*"):
            if not path.is_file():
                continue
            if path.name.startswith("."):
                continue
            if path.suffix == ".tmp":
                continue
            try:
                stat = path.stat()
            except FileNotFoundError:
                continue
            snapshot[str(path.relative_to(self.vault_dir))] = (stat.st_mtime_ns, stat.st_size)
        return snapshot


class VaultWatchdog:
    def __init__(
        self,
        gaps_path: str | pathlib.Path,
        *,
        silent_after_seconds: float = 60.0,
        poll_interval: float = 5.0,
        time_fn: Callable[[], float] | None = None,
    ) -> None:
        self.gaps_path = pathlib.Path(gaps_path)
        self.silent_after_seconds = silent_after_seconds
        self.poll_interval = poll_interval
        self._time_fn = time_fn or time.time
        self._heartbeats: dict[str, float] = {}
        self._flagged_workers: set[str] = set()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                name="vault-watchdog",
                daemon=True,
            )
            self._thread.start()

    def stop(self, timeout: float | None = None) -> None:
        self._stop_event.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=timeout)

    def heartbeat(self, worker_id: str, *, ts: float | None = None) -> None:
        now = self._time_fn() if ts is None else ts
        with self._lock:
            self._heartbeats[worker_id] = now
            self._flagged_workers.discard(worker_id)

    def unregister(self, worker_id: str) -> None:
        with self._lock:
            self._heartbeats.pop(worker_id, None)
            self._flagged_workers.discard(worker_id)

    def snapshot(self) -> dict[str, float]:
        with self._lock:
            return dict(self._heartbeats)

    def _run(self) -> None:
        while not self._stop_event.wait(self.poll_interval):
            self._check_workers()

    def _check_workers(self) -> None:
        now = self._time_fn()
        gaps: list[dict[str, Any]] = []

        with self._lock:
            for worker_id, last_seen in self._heartbeats.items():
                if worker_id in self._flagged_workers:
                    continue
                age = now - last_seen
                if age < self.silent_after_seconds:
                    continue
                self._flagged_workers.add(worker_id)
                gaps.append(
                    {
                        "kind": "critical_gap",
                        "worker_id": worker_id,
                        "reason": "silent_worker",
                        "severity": "critical",
                        "last_heartbeat": last_seen,
                        "detected_at": now,
                        "silence_seconds": age,
                    }
                )

        for gap in gaps:
            self._append_gap(gap)

    def _append_gap(self, gap: dict[str, Any]) -> None:
        self.gaps_path.parent.mkdir(parents=True, exist_ok=True)
        with self.gaps_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(gap, sort_keys=True) + "\n")


@dataclass
class Plugin:
    name: str
    version: str
    hooks: dict[str, list[Callable[..., Any]]] = field(default_factory=dict)


class PluginRegistry:
    _plugins: dict[str, Plugin] = {}
    _lock = threading.Lock()

    @classmethod
    def register(cls, name: str, version: str = "0.1.0") -> Callable[[type], type]:
        def decorator(plugin_cls: type) -> type:
            with cls._lock:
                cls._plugins[name] = Plugin(name=name, version=version)
            return plugin_cls
        return decorator

    @classmethod
    def get(cls, name: str) -> Plugin | None:
        with cls._lock:
            return cls._plugins.get(name)

    @classmethod
    def list(cls) -> list[Plugin]:
        with cls._lock:
            return list(cls._plugins.values())

    @classmethod
    def is_registered(cls, name: str) -> bool:
        with cls._lock:
            return name in cls._plugins

    @classmethod
    def unregister(cls, name: str) -> None:
        with cls._lock:
            cls._plugins.pop(name, None)

    @classmethod
    def hook(cls, plugin_name: str, event: str) -> Callable[[Callable], Callable]:
        def decorator(fn: Callable) -> Callable:
            with cls._lock:
                plugin = cls._plugins.get(plugin_name)
                if plugin is None:
                    raise ValueError(f"Plugin '{plugin_name}' is not registered")
                plugin.hooks.setdefault(event, []).append(fn)
            return fn
        return decorator

    @classmethod
    def trigger(cls, event: str, *args: Any, **kwargs: Any) -> list[Any]:
        results: list[Any] = []
        with cls._lock:
            plugins = list(cls._plugins.values())
        for plugin in plugins:
            for fn in plugin.hooks.get(event, []):
                results.append(fn(*args, **kwargs))
        return results


class CoworkSearch:
    """Manages SQLite FTS5 search indexing and retrieval for the .cowork vault."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)
        self.db_path = self.root / ".cowork" / "search.db"
        self._init_db()

    def _init_db(self):
        """Initialize the FTS5 virtual table for search."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            # We use an external content-less FTS5 table for flexibility, 
            # but for now, a simple content table is easier to maintain.
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5("
                "  id UNINDEXED, "
                "  content, "
                "  entities, "
                "  tokenize='porter unicode61'"
                ")"
            )

    @staticmethod
    def extract_entities(text: str) -> list[str]:
        """Extract [[wikilinks]] and #tags from text."""
        wikilinks = re.findall(r"(\[\[[^\]]+\]\])", text)
        # Tags: # followed by letters/numbers/underscores, not followed by more punctuation immediately
        tags = re.findall(r"(#[a-zA-Z0-9_]+)", text)
        return sorted(list(set(wikilinks + tags)))

    def index_note(self, note_id: str, content: str):
        """Upsert a note into the search index."""
        entities = " ".join(self.extract_entities(content))
        with sqlite3.connect(self.db_path) as conn:
            # FTS5 does not support direct UPSERT easily without a content table, 
            # so we delete and re-insert.
            conn.execute("DELETE FROM notes_fts WHERE id = ?", (note_id,))
            conn.execute(
                "INSERT INTO notes_fts(id, content, entities) VALUES (?, ?, ?)",
                (note_id, content, entities),
            )

    def search(self, query: str, limit: int = 10) -> list[dict[str, str]]:
        """Search the index and return ranked results."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            # Try exact phrase first
            safe_query = query.replace('"', '""')
            rows = conn.execute(
                "SELECT id, content FROM notes_fts WHERE notes_fts MATCH ? ORDER BY rank LIMIT ?",
                (f'"{safe_query}"', limit),
            ).fetchall()
            
            if not rows:
                # Fallback to individual keywords (ORed)
                # Remove punctuation and split
                keywords = re.findall(r"\w+", query)
                if keywords:
                    keyword_query = " OR ".join(keywords)
                    rows = conn.execute(
                        "SELECT id, content FROM notes_fts WHERE notes_fts MATCH ? ORDER BY rank LIMIT ?",
                        (keyword_query, limit),
                    ).fetchall()

            return [dict(row) for row in rows]

    def get_relevant_context(self, query: str, limit: int = 5) -> str:
        """Search the vault and return a formatted string of relevant past decisions."""
        results = self.search(query, limit=limit * 2) # Get extra results to filter terminals
        
        dag = CoworkConsensus(self.root)
        terminals = {d["id"] for d in dag.get_terminal_decisions()}
        
        # Filter for decisions and prioritize terminals
        decisions = [res for res in results if res["id"].startswith("consensus/")]
        
        final_decisions = []
        # First pass: add terminals
        for res in decisions:
            decision_id = res["id"].split("/")[-1]
            if decision_id in terminals:
                final_decisions.append(res)
        
        # Second pass: fill up to limit with non-terminals if needed
        for res in decisions:
            if len(final_decisions) >= limit:
                break
            if res not in final_decisions:
                final_decisions.append(res)

        if not final_decisions:
            return ""

        lines = ["GROUND TRUTH (Relevant Past Decisions):", ""]
        for res in final_decisions[:limit]:
            decision_id = res["id"].split("/")[-1]
            # Take the first line of content as the summary
            summary = res["content"].strip().split("\n")[0]
            marker = "" if decision_id in terminals else " [SUPERSEDED]"
            lines.append(f"- [{decision_id}] {summary}{marker}")
        
        return "\n".join(lines) + "\n"


class CoworkGapRegistry:
    """Manages the gaps.jsonl ledger for tracking technical debt and coverage gaps."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)
        self.ledger_path = self.root / ".cowork" / "gaps.jsonl"

    def record_gap(self, path: str, gap_type: str, severity: str, session_id: str, description: str):
        """Append a new gap entry to the ledger."""
        entry = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "path": normalize_path_to_posix(path),
            "gap_type": gap_type,
            "severity": severity,
            "session": session_id,
            "description": description,
            "status": "open",
        }
        with open(self.ledger_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def get_all_gaps(self) -> list[dict[str, object]]:
        """Read and return all entries from the gaps ledger."""
        if not self.ledger_path.exists():
            return []
        entries = []
        with open(self.ledger_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except Exception:
                        continue
        return entries


_TAG_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9._:-]*$")


@dataclass(frozen=True)
class XMLSchemaValidationResult:
    ok: bool
    missing_tags: tuple[str, ...]
    parse_error: str | None = None


class XMLSchemaValidator:
    def __init__(self, required_tags: Sequence[str]) -> None:
        normalized: list[str] = []
        for tag in required_tags:
            name = tag.strip()
            if not name:
                continue
            if not _TAG_NAME_RE.match(name):
                continue
            normalized.append(name)
        self.required_tags = tuple(normalized)

    def validate(self, text: str) -> bool:
        """Check if all required tags are present in the text."""
        result = self.get_validation_result(text)
        return result.ok

    def get_validation_result(self, text: str) -> XMLSchemaValidationResult:
        if not text or not text.strip():
            return XMLSchemaValidationResult(
                ok=False,
                missing_tags=self.required_tags,
                parse_error="empty response",
            )

        # Try robust regex extraction first as LLMs often produce malformed XML
        present = self._extract_present_tags_regex(text)
        missing = tuple(tag for tag in self.required_tags if tag not in present)
        
        return XMLSchemaValidationResult(
            ok=not missing,
            missing_tags=missing
        )

    def get_errors(self) -> list[str]:
        # Helper for tests
        return [f"missing-tag: {tag}" for tag in self.required_tags]

    def _extract_present_tags_regex(self, text: str) -> set[str]:
        present: set[str] = set()
        for tag in self.required_tags:
            # Match both <tag>...</tag> and <tag/>
            pattern = re.compile(
                rf"<\s*{re.escape(tag)}(?:\s+[^<>]*?)?>.*?<\s*/\s*{re.escape(tag)}\s*>|<\s*{re.escape(tag)}(?:\s+[^<>]*?)?/\s*>",
                re.DOTALL | re.IGNORECASE,
            )
            if pattern.search(text):
                present.add(tag)
        return present


class CoworkConsensus:
    """Formal DAG model for consensus decisions with supersession chains."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)
        self.ledger_path = self.root / ".cowork" / "consensus.jsonl"
        self._nodes: dict[str, dict] = {} # Key: entry_hash
        self._id_to_hashes: dict[str, set[str]] = defaultdict(set)
        self._superseded_hashes: set[str] = set()
        self._load_graph()

    def get_terminal_decisions(self, phase: str = "commit") -> list[dict]:
        """Return all nodes that are not superseded by any other node."""
        self._load_graph()
        terminals = []
        for h, data in self._nodes.items():
            if h not in self._superseded_hashes and data.get("phase") == phase:
                terminals.append(data)
        
        # Sort by sequence_id for deterministic output
        return sorted(terminals, key=lambda x: int(x.get("sequence_id", 0)))

    def detect_cycle(self, node_id: str, supersedes: list[str]) -> bool:
        """Check if adding a new node would create a circular dependency."""
        self._load_graph()
        if not supersedes:
            return False
            
        # Recursive check: if node_id is a parent of any sid in supersedes
        for sid in supersedes:
            if self._is_ancestor_of(node_id, sid):
                return True
        return False

    def validate_parents(self, supersedes: list[str]) -> list[str]:
        """Verify that all superseded IDs exist in the graph. Return missing IDs."""
        missing = []
        for sid in supersedes:
            if sid not in self._id_to_hashes:
                missing.append(sid)
        return missing

    def _load_graph(self) -> None:
        if not self.ledger_path.exists():
            return

        self._nodes = {}
        self._id_to_hashes = defaultdict(set)
        self._superseded_hashes = set()

        with open(self.ledger_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                    node_id = e["id"]
                    ehash = e.get("entry_hash")
                    if not ehash:
                        # Legacy entry fallback
                        ehash = f"legacy-{hashlib.sha256(line.encode()).hexdigest()[:10]}"
                    
                    self._nodes[ehash] = e
                    self._id_to_hashes[node_id].add(ehash)
                    
                    # Record supersession edges
                    for parent_id in e.get("supersedes", []):
                        # Mark all known hashes for that parent ID as superseded
                        for phash in self._id_to_hashes.get(parent_id, []):
                            self._superseded_hashes.add(phash)
                    
                    # Also record explicit parent hashes if present
                    for phash in e.get("parent_hashes", []):
                        self._superseded_hashes.add(phash)
                except Exception:
                    continue

    def _is_ancestor_of(self, target_id: str, start_id: str, visited: set | None = None) -> bool:
        """Depth-first search to check for lineage."""
        if target_id == start_id:
            return True
        if visited is None:
            visited = set()
        if start_id in visited:
            return False
        visited.add(start_id)

        # Get all hashes for the current start_id
        for h in self._id_to_hashes.get(start_id, []):
            node = self._nodes[h]
            for pid in node.get("supersedes", []):
                if self._is_ancestor_of(target_id, pid, visited):
                    return True
        return False


def serialize_prompt_payload(payload: PromptPayload) -> str:
    raw = json.dumps(asdict(payload), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def deserialize_prompt_payload(encoded: str) -> PromptPayload:
    raw = base64.urlsafe_b64decode(encoded.encode("ascii"))
    data = json.loads(raw.decode("utf-8"))
    # JSON round-trips tuples as lists; restore expected types
    if "context_paths" in data:
        data["context_paths"] = tuple(data["context_paths"])
    return PromptPayload(**data)


def _kill_child(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    
    try:
        # 1. Platform-aware process group kill
        kill_process_group(proc)
        
        # 2. Wait briefly for graceful exit
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return
            time.sleep(0.1)
            
        # 3. Force kill if still alive
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    except Exception:
        pass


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


def build_codex_env(tool_name: str = "codex") -> EnvBundle:
    """Initialize an isolated state directory for Codex."""
    base = pathlib.Path(tempfile.mkdtemp(prefix=f"coworker-{tool_name}-"))
    # Inherit existing level and increment
    level = int(os.environ.get("COWORKER_LEVEL", "0"))
    
    env = os.environ.copy()
    env.update({
        "XDG_STATE_HOME": str(base),
        "CODEX_CONFIG_DIR": str(base),
        "COWORKER_LEVEL": str(level + 1),
    })
    return EnvBundle(base_dir=base, env=env)

def build_gemini_env(tool_name: str = "gemini") -> EnvBundle:
    env = os.environ.copy()
    base = pathlib.Path(tempfile.mkdtemp(prefix=f"coworker-{tool_name}-"))
    # We leave GEMINI_HOME alone so it picks up the user's API key
    # but we could optionally redirect state if needed. For now, 
    # we just need the base tempdir for cleanup consistency.
    return EnvBundle(env=env, base_dir=base)


def find_project_root(start: str | pathlib.Path | None = None) -> pathlib.Path:
    """Search upwards from a start path for the project root (.cowork or .git)."""
    curr = pathlib.Path(start).resolve() if start is not None else pathlib.Path(os.getcwd()).resolve()
    for parent in [curr] + list(curr.parents):
        if (parent / ".cowork").exists() or (parent / ".git").exists():
            return parent
    return curr


def resolve_repo_path(
    path: str | pathlib.Path,
    *,
    project_root: str | pathlib.Path | None = None,
    must_exist: bool = False,
    flag: str = "path",
) -> pathlib.Path:
    """Resolve a user-provided path and ensure it stays inside the project root.

    Accepts platform-native paths and normalizes Windows-style relative separators
    when running on non-Windows hosts so tests and copied skills behave consistently.
    """
    root = find_project_root(project_root).resolve()
    raw = os.fspath(path)

    # On POSIX, normalize Windows-style relative separators for portability.
    normalized_raw = raw
    if os.name != "nt" and "\\" in normalized_raw:
        normalized_raw = normalized_raw.replace("\\", "/")

    # Reject Windows absolute paths on non-Windows hosts explicitly because
    # pathlib would otherwise treat them as relative literals.
    win_path = pathlib.PureWindowsPath(raw)
    if os.name != "nt" and win_path.is_absolute() and not raw.startswith("/"):
        raise ValueError(f"{flag} points outside the project root: {path}")

    candidate = pathlib.Path(normalized_raw)
    resolved = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()

    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"{flag} points outside the project root: {path}") from exc

    if must_exist and not resolved.exists():
        raise ValueError(f"{flag} contains missing path(s): {path}")

    return resolved


def infer_project_root(paths: Iterable[str], fallback: str | pathlib.Path | None = None) -> pathlib.Path:
    """Infer the most relevant project root from explicit input paths."""
    first_candidate: pathlib.Path | None = None
    for raw in paths:
        candidate = pathlib.Path(raw).resolve()
        if candidate.is_file():
            candidate = candidate.parent
        elif not candidate.exists():
            candidate = candidate.parent
        if first_candidate is None:
            first_candidate = candidate
        root = find_project_root(candidate)
        if (root / ".git").exists() or (root / ".cowork").exists():
            return root
    if first_candidate is not None:
        return first_candidate
    return find_project_root(fallback)


def find_skill_root() -> pathlib.Path:
    """Search upwards from this file to find the root of the skill ecosystem."""
    # Anchored to coworker-main/scripts/coworker_lib.py
    # parents[0] is scripts/, parents[1] is coworker-main/, parents[2] is skills/
    return pathlib.Path(__file__).resolve().parents[2]


def load_config(root: pathlib.Path | None = None) -> dict[str, object]:
    """Read and return the merged project and global configuration from JSON and Markdown profiles."""
    try:
        # Resolve project root once
        _root = root if root is not None else find_project_root()
        
        # 1. Start with JSON config paths
        # Order: Global -> Local (local overrides global)
        config_paths = []
        
        # Skill-level global config
        skill_root = find_skill_root()
        config_paths.append(skill_root / "coworker-main" / "config.json")
        
        # Project-level local config
        config_paths.append(_root / ".cowork" / "config.json")

        merged_config = {
            "master": "gemini",
            "models": {},
            "roles": {}
        }
        
        for config_path in config_paths:
            if not config_path.exists():
                continue
            with open(config_path, "r", encoding="utf-8") as f:
                try:
                    config = json.load(f)
                    # Deep merge models and roles
                    if "models" in config: merged_config["models"].update(config["models"])
                    if "roles" in config: merged_config["roles"].update(config["roles"])
                    if "master" in config: merged_config["master"] = config["master"]
                    # Priority for local repo_id
                    if "repo_id" in config: merged_config["repo_id"] = config["repo_id"]
                except Exception:
                    continue
        
        # 2. Layer in Markdown Profiles
        profiles_dir = _root / ".cowork" / "profiles"
        if profiles_dir.exists():
            for profile_path in sorted(profiles_dir.glob("*.md")):
                if profile_path.name == "Index.md":
                    continue
                try:
                    text = profile_path.read_text(encoding="utf-8")
                    frontmatter, _ = _split_frontmatter(text)
                    provider_name = frontmatter.get("name", profile_path.stem)
                    
                    # Merge models
                    if "models" in frontmatter:
                        if provider_name not in merged_config["models"]:
                            merged_config["models"][provider_name] = {}
                        # Normalize keys to strings for YAML compatibility
                        normalized_models = {str(k): v for k, v in frontmatter["models"].items()}
                        merged_config["models"][provider_name].update(normalized_models)
                    
                    # Merge roles
                    if "roles" in frontmatter:
                        merged_config["roles"].update(frontmatter["roles"])
                    
                    # Resolve master (support both boolean and string "true")
                    master_val = frontmatter.get("master")
                    if master_val is True or str(master_val).lower() == "true":
                        merged_config["master"] = provider_name
                except Exception:
                    continue

        return merged_config
    except Exception:
        return {}


def ensure_cowork_init(root_hint: str | pathlib.Path | None = None) -> pathlib.Path:
    """Ensure .cowork/ directory and default files exist in the project root."""
    root = find_project_root(root_hint)
    cowork_dir = root / ".cowork"

    # Only initialize if we are in a proper project (has .git or already has .cowork)
    # UNLESS a root_hint was explicitly provided (usually for tests/initialization)
    if not root_hint and not (root / ".git").exists() and not cowork_dir.exists():
        return root

    cowork_dir.mkdir(exist_ok=True)
    for dirname in ("sessions", "consensus", "notes", "templates", "artifacts", "rooms", "profiles", "staging"):
        (cowork_dir / dirname).mkdir(exist_ok=True)

    # 1. Initialize JSON config if missing
    config_path = cowork_dir / "config.json"
    if not config_path.exists():
        default_config = {
            "repo_id": str(uuid.uuid4()),
            "master": "gemini",
            "models": {
                "gemini": {},
                "ollama": {},
                "opencode": {}
            },
            "roles": {}
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(default_config, f, indent=2)
    else:
        # Ensure repo_id exists in existing config
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            if "repo_id" not in config:
                config["repo_id"] = str(uuid.uuid4())
                with open(config_path, "w", encoding="utf-8") as f:
                    json.dump(config, f, indent=2)
        except Exception:
            pass

    # 2. Initialize default Profiles if profiles dir is empty
    profiles_dir = cowork_dir / "profiles"
    if not any(profiles_dir.glob("*.md")):
        # Read from current config to populate defaults
        config = load_config(root)
        models = config.get("models", {})
        
        for provider, provider_models in models.items():
            is_master = "true" if config.get("master") == provider else "false"
            profile_content = f"""---
name: {provider}
master: {is_master}
models:
{json.dumps(provider_models, indent=2).replace('{', '').replace('}', '').replace('"', '').strip()}
---
# {provider.capitalize()} Profile

Default profile for the {provider} provider.
"""
            (profiles_dir / f"{provider}.md").write_text(profile_content, encoding="utf-8")
        
        # 3. Create Profiles Index
        _rebuild_profiles_index(root)

    # 4. Install Git Hooks
    install_precommit_hook(root)

    agents_path = cowork_dir / "AGENTS.md"
    if not agents_path.exists():
        default_agents = (
            "- You are a specialized COWORKER agent.\n"
            "- Your goal is to be BRIEF and provide high-signal output.\n"
        )
        agents_path.write_text(default_agents, encoding="utf-8")

    return root


def _render_frontmatter(data: dict[str, object]) -> str:
    """Render a dictionary as YAML frontmatter."""
    lines = ["---"]
    yaml_text = yaml.dump(data, default_flow_style=False, sort_keys=False)
    lines.append(yaml_text.strip())
    lines.append("---")
    return "\n".join(lines) + "\n"


def _split_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """Split a markdown file into YAML frontmatter and body."""
    if not text.startswith("---\n"):
        return {}, text
    marker = "\n---\n"
    end = text.find(marker, 4)
    if end == -1:
        # Check for three-dash end if it's the very last line
        if text.endswith("\n---"):
            end = len(text) - 4
            frontmatter_text = text[4:end]
            body = ""
        else:
            return {}, text
    else:
        frontmatter_text = text[4:end]
        body = text[end + len(marker):]
    
    try:
        data = yaml.safe_load(frontmatter_text)
        if not isinstance(data, dict):
            return {}, text
        return data, body
    except Exception:
        return {}, text


def render_wikilink(target: str, display: str | None = None) -> str:
    return f"[[{target}|{display}]]" if display else f"[[{target}]]"


def compute_merkle_hash(entry: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 fingerprint for a consensus entry."""
    # Exclude the entry_hash itself to avoid circularity
    canonical_entry = {k: v for k, v in entry.items() if k != "entry_hash"}
    
    # Sort keys for canonical representation
    canonical_json = json.dumps(canonical_entry, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def _render_session_note(full_state: dict[str, object], transcript: str, session_id: str) -> str:
    related_decisions = [
        render_wikilink(f"consensus/{decision_id}")
        for decision_id in full_state.get("related_decisions", [])
    ]
    frontmatter = {
        "id": session_id,
        "schema": full_state.get("schema"),
        "timestamp": full_state.get("timestamp"),
        "config_hash": full_state.get("config_hash"),
        "providers": full_state.get("providers", []),
        "related_decisions": related_decisions,
        "tags": ["coworker", str(full_state.get("schema", "session"))],
    }
    body = transcript.rstrip() + "\n"
    return _render_frontmatter(frontmatter) + "\n" + body


def _render_consensus_note(entry: dict[str, object]) -> str:
    decision_id = str(entry["id"])
    session_id = str(entry["session"])
    frontmatter = {
        "decision_id": decision_id,
        "timestamp": entry.get("timestamp"),
        "confidence": entry.get("confidence"),
        "phase": entry.get("phase", "commit"),
        "session": render_wikilink(f"sessions/{session_id}"),
        "discussed_in": [render_wikilink(f"sessions/{session_id}")],
        "supersedes": entry.get("supersedes", []),
        "tags": ["decision", "consensus"],
    }
    body = (
        f"# {decision_id}\n\n"
        f"- Decision: {entry.get('decision')}\n"
        f"- Session: {render_wikilink(f'sessions/{session_id}')}\n"
        f"- Confidence: {entry.get('confidence')}\n"
    )
    return _render_frontmatter(frontmatter) + "\n" + body


def _render_evergreen_note(
    note_id: str,
    title: str,
    body: str,
    schema: str,
    status: str,
    tags: list[str],
    related_decisions: list[str],
) -> str:
    frontmatter = {
        "id": note_id,
        "schema": schema,
        "status": status,
        "tags": tags,
        "related_decisions": [render_wikilink(f"consensus/{decision_id}") for decision_id in related_decisions],
    }
    return _render_frontmatter(frontmatter) + "\n" + f"# {title}\n\n" + body.rstrip() + "\n"


def _load_consensus_entries(root: pathlib.Path) -> list[dict[str, object]]:
    consensus_path = root / ".cowork" / "consensus.jsonl"
    if not consensus_path.exists():
        return []
    entries: list[dict[str, object]] = []
    for line in consensus_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except Exception:
            continue
    return entries


def _rebuild_consensus_index(root: pathlib.Path) -> None:
    consensus_dir = root / ".cowork" / "consensus"
    if not consensus_dir.exists():
        return
    
    dag = CoworkConsensus(root)
    terminals = dag.get_terminal_decisions()
    search = CoworkSearch(root)
    
    lines = ["# Consensus Index", ""]
    
    # Process terminals first (roots of the active truth)
    processed_hashes = set()
    
    def _render_chain(ehash: str, depth: int = 0):
        if ehash in processed_hashes:
            return
        processed_hashes.add(ehash)
        
        entry = dag._nodes.get(ehash)
        if not entry:
            return

        indent = "  " * depth
        prefix = "- " if depth == 0 else "└─ "
        
        decision_text = entry.get("decision", entry["id"])
        # Summary is first line
        summary = decision_text.strip().split("\n")[0]
        
        confidence = entry.get("confidence", "")
        phase = entry.get("phase", "commit")
        suffix_parts = []
        if confidence: suffix_parts.append(f"Confidence: {confidence}")
        if phase == "propose": suffix_parts.append("PROPOSAL")
        
        suffix = f" ({', '.join(suffix_parts)})" if suffix_parts else ""
        lines.append(f"{indent}{prefix}{render_wikilink(f'consensus/{entry['id']}')} {summary}{suffix}".rstrip())
        
        # Recurse into parents (superseded nodes)
        for parent_id in entry.get("supersedes", []):
            for phash in dag._id_to_hashes.get(parent_id, []):
                _render_chain(phash, depth + 1)

    # Sort terminals by sequence_id descending (newest first)
    for t in sorted(terminals, key=lambda x: int(x.get("sequence_id", 0)), reverse=True):
        ehash = t.get("entry_hash")
        if ehash:
            _render_chain(ehash)
        
    # Index the chain representation in FTS5
    for ehash, entry in dag._nodes.items():
        search.index_note(f"consensus/{entry['id']}", entry.get("decision", ""))

    (consensus_dir / "Index.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _rebuild_notes_index(root: pathlib.Path) -> None:
    notes_dir = root / ".cowork" / "notes"
    note_paths = sorted(
        [path for path in notes_dir.glob("*.md") if path.name != "Index.md"],
        key=lambda path: path.name,
    )
    search = CoworkSearch(root)
    lines = ["# Notes Index", ""]
    for note_path in note_paths:
        text = note_path.read_text(encoding="utf-8")
        frontmatter, body = _split_frontmatter(text)
        search.index_note(f"notes/{note_path.stem}", body)
        title = next((line[2:].strip() for line in body.splitlines() if line.startswith("# ")), note_path.stem)
        schema = frontmatter.get("schema", "")
        status = frontmatter.get("status", "")
        suffix_parts = [part for part in (schema, status) if part]
        suffix = f" ({', '.join(suffix_parts)})" if suffix_parts else ""
        lines.append(f"- {render_wikilink(f'notes/{note_path.stem}')} {title}{suffix}".rstrip())
    (notes_dir / "Index.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def mark_search_performed(session_id: str, query: str, result_ids: list[str], project_root: str | pathlib.Path | None = None) -> None:
    """Record a proof-of-search artifact for the current session."""
    root = find_project_root(project_root)
    art_dir = root / ".cowork" / "artifacts" / session_id
    art_dir.mkdir(parents=True, exist_ok=True)
    proof_path = art_dir / "search-proof.json"
    
    proof = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "query": query,
        "result_ids": result_ids
    }
    proof_path.write_text(json.dumps(proof, indent=2), encoding="utf-8")


def has_search_proof(session_id: str, project_root: str | pathlib.Path | None = None) -> bool:
    """Check if a proof-of-search exists for the current session."""
    root = find_project_root(project_root)
    proof_path = root / ".cowork" / "artifacts" / session_id / "search-proof.json"
    return proof_path.exists()


def _rebuild_profiles_index(root: pathlib.Path) -> None:
    """Generate Index.md for the profiles directory."""
    profiles_dir = root / ".cowork" / "profiles"
    if not profiles_dir.exists():
        return
        
    profile_paths = sorted(
        [path for path in profiles_dir.glob("*.md") if path.name != "Index.md"],
        key=lambda path: path.name,
    )
    
    lines = ["# Agent Profiles", "", "Active provider and agent definitions.", ""]
    config = load_config(root)
    
    for path in profile_paths:
        text = path.read_text(encoding="utf-8")
        frontmatter, _ = _split_frontmatter(text)
        name = frontmatter.get("name", path.stem)
        master_marker = " 👑 (Master)" if config.get("master") == name else ""
        lines.append(f"- {render_wikilink('profiles/' + path.stem)} {name}{master_marker}")
        
    (profiles_dir / "Index.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")



def _rebuild_sessions_index(root: pathlib.Path) -> None:
    sessions_dir = root / ".cowork" / "sessions"
    if not sessions_dir.exists():
        return
    note_paths = sorted(
        [path for path in sessions_dir.glob("*.md") if path.name != "Index.md"],
        key=lambda path: path.name,
        reverse=True,
    )
    search = CoworkSearch(root)
    lines = ["# Sessions Index", ""]
    for note_path in note_paths:
        text = note_path.read_text(encoding="utf-8")
        frontmatter, body = _split_frontmatter(text)
        search.index_note(f"sessions/{note_path.stem}", body)
        lines.append(f"- {render_wikilink(f'sessions/{note_path.stem}')}")
    (sessions_dir / "Index.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _rebuild_vault_index(root: pathlib.Path) -> None:
    _rebuild_sessions_index(root)
    _rebuild_profiles_index(root)
    sessions_dir = root / ".cowork" / "sessions"
    latest_session = next(iter(sorted(sessions_dir.glob("*.md"), key=lambda path: path.name, reverse=True)), None)
    lines = [
        "# Cowork Vault",
        "",
        f"- {render_wikilink('sessions/' + latest_session.stem)}" if latest_session else "- Latest Session: _None yet_",
        f"- {render_wikilink('sessions/Index')}",
        f"- {render_wikilink('consensus/Index')}",
        f"- {render_wikilink('notes/Index')}",
        f"- {render_wikilink('profiles/Index')}",
        f"- {render_wikilink('VISION.md')}",
        f"- {render_wikilink('AGENTS.md')}",
        f"- {render_wikilink('templates/')}",
    ]
    if latest_session:
        lines.append(f"")
        lines.append(f"Current entry point: {render_wikilink(f'sessions/{latest_session.stem}')}")
    (root / ".cowork" / "Index.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_evergreen_note(
    note_id: str,
    title: str,
    body: str,
    schema: str = "pattern",
    status: str = "draft",
    tags: list[str] | None = None,
    related_decisions: list[str] | None = None,
    project_root: str | pathlib.Path | None = None,
) -> pathlib.Path:
    root = ensure_cowork_init(project_root)
    tags = tags or []
    related_decisions = related_decisions or []
    notes_dir = root / ".cowork" / "notes"
    note_path = notes_dir / f"{note_id}.md"
    note_path.write_text(
        _render_evergreen_note(
            note_id=note_id,
            title=title,
            body=body,
            schema=schema,
            status=status,
            tags=tags,
            related_decisions=related_decisions,
        ),
        encoding="utf-8",
    )
    CoworkSearch(root).index_note(f"notes/{note_id}", body)
    # Offload maintenance to background pool
    pool = CoworkBackgroundPool.get()
    pool.submit(_rebuild_notes_index, root)
    pool.submit(_rebuild_vault_index, root)
    return note_path


def log_session(
    schema: str,
    transcript: str,
    state: dict,
    artifacts: dict[str, str] | None = None,
    project_root: str | pathlib.Path | None = None,
) -> str:
    """Log a coworker session to the note-first .cowork/ layout and return its session ID."""
    root = ensure_cowork_init(project_root)
    ts = datetime.datetime.now().strftime("%Y-%m-%d-%H%M")
    
    # Generate a unique hash for the session
    content_to_hash = f"{schema}-{transcript}-{json.dumps(state, sort_keys=True)}"
    session_hash = hashlib.sha256(content_to_hash.encode()).hexdigest()[:6]
    
    session_id = f"{ts}-{schema}-{session_hash}"

    # Capture config hash for staleness detection
    config_path = root / ".cowork" / "config.json"
    config_hash = "none"
    if config_path.exists():
        config_hash = hashlib.sha256(config_path.read_bytes()).hexdigest()[:8]

    full_state = {
        "id": session_id,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "schema": schema,
        "config_hash": config_hash,
        **state
    }

    # Write note-first session markdown for Obsidian-style workflows.
    sessions_dir = root / ".cowork" / "sessions"
    session_note_path = sessions_dir / f"{session_id}.md"
    session_note_path.write_text(
        _render_session_note(full_state, transcript, session_id),
        encoding="utf-8",
    )

    CoworkSearch(root).index_note(f"sessions/{session_id}", transcript)

    # Write artifacts
    if artifacts:
        note_art_dir = root / ".cowork" / "artifacts" / session_id
        note_art_dir.mkdir(parents=True, exist_ok=True)
        for name, content in artifacts.items():
            (note_art_dir / name).write_text(content, encoding="utf-8")

    # Offload maintenance to background pool
    pool = CoworkBackgroundPool.get()
    pool.submit(_rebuild_vault_index, root)
    return session_id


@enforce_vault
def update_consensus(decision_id: str, decision: str, session_id: str, confidence: float, supersedes: list[str] | None = None, phase: str = "commit", project_root: str | pathlib.Path | None = None) -> None:
    """Append a resolved decision to .cowork/consensus.jsonl with causal metadata."""
    root = ensure_cowork_init(project_root)
    consensus_path = root / ".cowork" / "consensus.jsonl"
    config = load_config(root)
    repo_id = str(config.get("repo_id", "local"))
    
    _supersedes = supersedes or []
    dag = CoworkConsensus(root)
    
    # 1. Cycle Detection
    if dag.detect_cycle(decision_id, _supersedes):
        raise ValueError(f"Circular supersession detected: adding {decision_id} superseding {_supersedes} would create a cycle.")
    
    # 2. Zombie Parent Detection (warn/log gap but allow append for history)
    zombies = dag.validate_parents(_supersedes)
    if zombies:
        registry = CoworkGapRegistry(root)
        for z in zombies:
            registry.record_gap(
                path="consensus.jsonl",
                gap_type="zombie_reference",
                severity="high",
                session_id=session_id,
                description=f"Decision {decision_id} supersedes missing decision ID {z}."
            )

    # 3. Resolve Lamport Clock (Sequence ID)
    current_entries = _load_consensus_entries(root)
    max_seq = max([int(e.get("sequence_id", 0)) for e in current_entries] or [0])
    sequence_id = max_seq + 1

    # 4. Resolve Parent Hashes (Merkle-DAG edges)
    # Find the latest hashes for each superseded decision ID
    parent_hashes = []
    if _supersedes:
        # Build map of ID -> latest_hash
        id_to_hash = {}
        for e in current_entries:
            id_to_hash[e["id"]] = e.get("entry_hash", "legacy")
        
        for sid in _supersedes:
            phash = id_to_hash.get(sid)
            if phash:
                parent_hashes.append(phash)

    entry = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "id": decision_id,
        "decision": decision,
        "session": session_id,
        "confidence": confidence,
        "phase": phase,
        "supersedes": _supersedes,
        "sequence_id": sequence_id,
        "origin_repo": repo_id,
        "parent_hashes": sorted(parent_hashes)
    }
    
    # 5. Compute and inject entry_hash
    entry["entry_hash"] = compute_merkle_hash(entry)

    with open(consensus_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

    consensus_dir = root / ".cowork" / "consensus"
    note_path = consensus_dir / f"{decision_id}.md"
    note_path.write_text(_render_consensus_note(entry), encoding="utf-8")
    
    # Offload maintenance to background pool
    pool = CoworkBackgroundPool.get()
    pool.submit(_rebuild_consensus_index, root)
    pool.submit(_rebuild_vault_index, root)


def validate_consensus_note_against_ledger(
    decision_id: str,
    project_root: str | pathlib.Path | None = None,
) -> bool:
    root = ensure_cowork_init(project_root)
    entries = _load_consensus_entries(root)
    entry = next((item for item in reversed(entries) if str(item.get("id")) == decision_id), None)
    if entry is None:
        return False
    note_path = root / ".cowork" / "consensus" / f"{decision_id}.md"
    if not note_path.exists():
        return False
    expected = _render_consensus_note(entry)
    actual = note_path.read_text(encoding="utf-8")
    return actual == expected


def migrate_history_to_sessions(
    project_root: str | pathlib.Path | None = None,
) -> list[str]:
    root = ensure_cowork_init(project_root)
    history_dir = root / ".cowork" / "history"
    if not history_dir.exists():
        return []
    sessions_dir = root / ".cowork" / "sessions"
    migrated: list[str] = []
    for session_dir in sorted([path for path in history_dir.iterdir() if path.is_dir()], key=lambda p: p.name):
        state_path = session_dir / "state.json"
        transcript_path = session_dir / "transcript.md"
        if not state_path.exists() or not transcript_path.exists():
            continue
        try:
            full_state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        session_id = str(full_state.get("id") or session_dir.name)
        note_path = sessions_dir / f"{session_id}.md"
        body = strip_thought_blocks(transcript_path.read_text(encoding="utf-8"))
        note_path.write_text(_render_session_note(full_state, body, session_id), encoding="utf-8")
        legacy_artifacts = session_dir / "artifacts"
        if legacy_artifacts.exists():
            target_artifacts = root / ".cowork" / "artifacts" / session_id
            target_artifacts.mkdir(parents=True, exist_ok=True)
            for artifact in legacy_artifacts.iterdir():
                if artifact.is_file():
                    shutil.copy2(artifact, target_artifacts / artifact.name)
        safe_rmtree(session_dir)
        migrated.append(session_id)
    return migrated


def _iter_session_note_paths(root: pathlib.Path) -> list[pathlib.Path]:
    sessions_dir = root / ".cowork" / "sessions"
    if sessions_dir.exists():
        notes = sorted(sessions_dir.glob("*.md"), key=lambda p: p.name, reverse=True)
        if notes:
            return notes
    return []


def get_recent_history(limit: int = 1, schema: str | None = None) -> str:
    """Read the latest session transcripts for recall. Reduced limit to prevent context bloat."""
    try:
        root = find_project_root()
        note_paths = _iter_session_note_paths(root)
        if note_paths:
            blocks = []
            count = 0
            for note_path in note_paths:
                if count >= limit:
                    break
                frontmatter, body = _split_frontmatter(note_path.read_text(encoding="utf-8"))
                if schema and frontmatter.get("schema") != schema:
                    continue
                content = strip_thought_blocks(body)
                if len(content) > 2000:
                    content = content[:2000] + "\n... [TRANSCRIPT TRUNCATED FOR CONTEXT SPACE] ..."
                blocks.append(
                    f"<previous_session id='{frontmatter.get('id', note_path.stem)}' schema='{frontmatter.get('schema', '')}'>\n"
                    f"{content.strip()}\n"
                    f"</previous_session>"
                )
                count += 1
            if blocks:
                return f"<recent_history>\n" + "\n\n".join(blocks) + "\n</recent_history>\n\n"

        history_dir = root / ".cowork" / "history"
        if not history_dir.exists():
            return ""

        sessions = sorted(
            [d for d in history_dir.iterdir() if d.is_dir()],
            key=lambda d: d.name,
            reverse=True
        )

        blocks = []
        count = 0
        for session_dir in sessions:
            if count >= limit:
                break
                
            state_path = session_dir / "state.json"
            transcript_path = session_dir / "transcript.md"
            
            if not state_path.exists() or not transcript_path.exists():
                continue
                
            with open(state_path, "r", encoding="utf-8") as f:
                state = json.load(f)
            
            if schema and state.get("schema") != schema:
                continue

            content = transcript_path.read_text(encoding="utf-8")
            content = strip_thought_blocks(content)
            
            # Truncate very long transcripts
            if len(content) > 2000:
                content = content[:2000] + "\n... [TRANSCRIPT TRUNCATED FOR CONTEXT SPACE] ..."
            
            blocks.append(
                f"<previous_session id='{state.get('id')}' schema='{state.get('schema')}'>\n"
                f"{content.strip()}\n"
                f"</previous_session>"
            )
            count += 1

        if not blocks:
            return ""
            
        return f"<recent_history>\n" + "\n\n".join(blocks) + "\n</recent_history>\n\n"
    except Exception:
        return ""


def get_recent_history_text(limit: int = 1, schema: str | None = None, budget_manager: TokenBudgetManager | None = None) -> str:
    """Read the latest session transcripts for provider-visible recall without XML wrappers."""
    try:
        root = find_project_root()
        note_paths = _iter_session_note_paths(root)
        if note_paths:
            blocks = []
            count = 0
            for note_path in note_paths:
                if count >= limit:
                    break
                frontmatter, body = _split_frontmatter(note_path.read_text(encoding="utf-8"))
                if schema and frontmatter.get("schema") != schema:
                    continue
                content = strip_thought_blocks(body).strip()
                
                # Use smart truncation if budget manager is provided
                if budget_manager:
                    content = budget_manager.truncate_turns(content)
                elif len(content) > 2000:
                    content = content[:2000] + "\n... [TRANSCRIPT TRUNCATED FOR CONTEXT SPACE] ..."

                blocks.append(
                    f"Previous session {frontmatter.get('id', note_path.stem)} [{frontmatter.get('schema', '')}]:\n"
                    f"{content}"
                )
                count += 1
            if blocks:
                return "\n\n".join(blocks)

        history_dir = root / ".cowork" / "history"
        if not history_dir.exists():
            return ""

        sessions = sorted(
            [d for d in history_dir.iterdir() if d.is_dir()],
            key=lambda d: d.name,
            reverse=True
        )

        blocks = []
        count = 0
        for session_dir in sessions:
            if count >= limit:
                break

            state_path = session_dir / "state.json"
            transcript_path = session_dir / "transcript.md"
            if not state_path.exists() or not transcript_path.exists():
                continue

            with open(state_path, "r", encoding="utf-8") as f:
                state = json.load(f)

            if schema and state.get("schema") != schema:
                continue

            content = strip_thought_blocks(transcript_path.read_text(encoding="utf-8")).strip()
            if len(content) > 2000:
                content = content[:2000] + "\n... [TRANSCRIPT TRUNCATED FOR CONTEXT SPACE] ..."

            blocks.append(
                f"Previous session {state.get('id')} [{state.get('schema')}]:\n"
                f"{content}"
            )
            count += 1

        return "\n\n".join(blocks)
    except Exception:
        return ""


def get_consensus_summary(limit: int = 10) -> str:
    """Read the latest terminal (non-superseded) confirmed decisions."""
    try:
        root = find_project_root()
        dag = CoworkConsensus(root)
        terminals = dag.get_terminal_decisions()
        
        if not terminals:
            return ""

        # Take the most recent N
        recent = terminals[-limit:]
        decisions = [
            f"- [{d.get('id')}] {d.get('decision')} (Confidence: {d.get('confidence')})"
            for d in recent
        ]

        return (
            "<consensus_ledger>\n"
            "The following decisions have been previously resolved and must be respected:\n"
            + "\n".join(decisions) +
            "\n</consensus_ledger>\n\n"
        )
    except Exception:
        return ""


def get_consensus_summary_text(limit: int = 10) -> str:
    """Read the latest terminal (non-superseded) confirmed decisions without XML wrappers."""
    try:
        root = find_project_root()
        dag = CoworkConsensus(root)
        terminals = dag.get_terminal_decisions()
        
        if not terminals:
            return "No confirmed consensus decisions yet."

        # Take the most recent N
        recent = terminals[-limit:]
        decisions = [
            f"- [{d.get('id')}] {d.get('decision')} (Confidence: {d.get('confidence')})"
            for d in recent
        ]

        return "\n".join(decisions)
    except Exception:
        return "No confirmed consensus decisions yet."


def get_coworker_guidelines() -> str:
    """Read base instructions and modular fragments, returning them wrapped in XML tags."""
    content = get_coworker_guidelines_text()
    if not content:
        return ""
    return f"<repository_guidelines>\n{content}\n</repository_guidelines>\n\n"


def get_coworker_guidelines_text() -> str:
    """Read the base AGENTS.md and merge all fragments in instructions.d/ as plain text."""
    try:
        root = find_project_root()
        cowork_dir = root / ".cowork"
        agents_path = cowork_dir / "AGENTS.md"
        instructions_dir = cowork_dir / "instructions.d"

        parts: list[str] = []
        if agents_path.exists():
            parts.append(agents_path.read_text(encoding="utf-8").strip())

        if instructions_dir.exists():
            for fragment_path in sorted(instructions_dir.glob("*.md")):
                text = fragment_path.read_text(encoding="utf-8").strip()
                if text:
                    # Strip frontmatter if present
                    if text.startswith("---\n"):
                        _, body = _split_frontmatter(text)
                        text = body.strip()
                    parts.append(text)

        return "\n\n".join(parts).strip()
    except Exception:
        return ""


def get_vision_summary() -> str:
    """Read the optional .cowork/VISION.md file."""
    try:
        root = find_project_root()
        vision_path = root / ".cowork" / "VISION.md"
        if not vision_path.exists():
            return ""
        content = vision_path.read_text(encoding="utf-8").strip()
        return f"<product_vision>\n{content}\n</product_vision>\n\n"
    except Exception:
        return ""


def render_analysis_prompt(payload: PromptPayload) -> str:
    """Read a list of files and answer a question, with smart truncation."""
    parts: list[str] = []
    
    # Initialize Budget Manager
    budget = TokenBudgetManager(token_limit=8000)
    
    # Automated Grounding (Search First)
    session_id = get_active_session_id()
    auto_search_context = ""
    if session_id and not has_search_proof(session_id):
        try:
            search = CoworkSearch()
            auto_search_context = search.get_relevant_context(payload.primary_text)
            if auto_search_context.strip():
                auto_search_context = f"GROUND TRUTH (Auto-Injected Search First):\n{auto_search_context}"
        except Exception:
            pass

    if payload.guidelines.strip():
        parts.append(f"Repository guidelines:\n{strip_known_structured_tags(payload.guidelines).strip()}")
    if payload.consensus.strip():
        parts.append(f"Prior decisions:\n{strip_known_structured_tags(payload.consensus).strip()}")
    
    if auto_search_context:
        parts.append(auto_search_context)

    if payload.vision.strip():
        parts.append(f"Product vision:\n{strip_known_structured_tags(payload.vision).strip()}")
    
    # Add Recent History (Smart Truncated)
    history = get_recent_history_text(limit=2, budget_manager=budget)
    if history:
        parts.append(f"Recent history:\n{history}")
        
    if payload.autonomous_context.strip():
        parts.append(payload.autonomous_context.strip())
    if payload.system.strip():
        parts.append(payload.system.strip())

    if payload.use_attached_files:
        if payload.context_paths:
            parts.append("The following files are available in the workspace. Read only these files when answering:")
            parts.extend(f"- {p}" for p in payload.context_paths)
        else:
            parts.append("Use only the attached files.")
    else:
        # Add Corpus (Smart Truncated)
        parts.append("Use only the corpus below.")
        parts.append(f"<corpus>\n{payload.corpus.rstrip()}\n</corpus>")

    parts.append(f"Question: {payload.primary_text}")
    return "\n\n".join(parts).rstrip() + "\n"


def render_generation_prompt(payload: PromptPayload) -> str:
    """Generate a file based on a spec, with smart truncation."""
    parts: list[str] = []
    budget = TokenBudgetManager(token_limit=8000)
    
    # Automated Grounding (Search First)
    session_id = get_active_session_id()
    auto_search_context = ""
    if session_id and not has_search_proof(session_id):
        try:
            search = CoworkSearch()
            auto_search_context = search.get_relevant_context(payload.primary_text)
            if auto_search_context.strip():
                auto_search_context = f"GROUND TRUTH (Auto-Injected Search First):\n{auto_search_context}"
        except Exception:
            pass

    if payload.guidelines.strip():
        parts.append(f"Repository guidelines:\n{strip_known_structured_tags(payload.guidelines).strip()}")
    if payload.consensus.strip():
        parts.append(f"Prior decisions:\n{strip_known_structured_tags(payload.consensus).strip()}")
    
    if auto_search_context:
        parts.append(auto_search_context)

    if payload.vision.strip():
        parts.append(f"Product vision:\n{strip_known_structured_tags(payload.vision).strip()}")
    
    # Add Recent History (Smart Truncated)
    history = get_recent_history_text(limit=1, budget_manager=budget)
    if history:
        parts.append(f"Recent history:\n{history}")

    if payload.autonomous_context.strip():
        parts.append(payload.autonomous_context.strip())
    if payload.system.strip():
        parts.append(payload.system.strip())

    parts.extend(
        [
            f"Target path: {payload.target}",
            "Generate the file contents for that target path.",
            "Do not call tools. Do not write files yourself.",
            "Return exactly one block in this format:",
            "<<<FILE_CONTENT_BEGIN>>>",
            "<file contents here>",
            "<<<FILE_CONTENT_END>>>",
            "",
            "MANDATORY XML SCHEMA:",
            "You MUST include the following XML tag in your output (outside the main content if necessary):",
            "- <verification_command>...</verification_command> (The shell command to verify your changes)",
            "",
        ]
    )
    if payload.context_paths:
        parts.append("Reference files (read these for style and import patterns):")
        parts.extend(f"- {p}" for p in payload.context_paths)
    if payload.context:
        parts.append(f"Reference context:\n{payload.context.rstrip()}")
    
    parts.append(f"Write: {payload.primary_text}")
    return "\n\n".join(parts).rstrip() + "\n"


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


def looks_like_codex_failure(stdout: str, stderr: str) -> bool:
    hay = f"{stdout}\n{stderr}".lower()
    # Header contains 'not found'? No, but let's be safe.
    # The header usually starts with 'OpenAI Codex' or '--------'
    if "error:" in hay:
        return True
    needles = (
        "quota exceeded",
        "unauthorized",
        "not configured",
    )
    return any(needle in hay for needle in needles)


def classify_provider_failure(
    provider: str,
    returncode: int,
    stdout: str,
    stderr: str,
) -> str | None:
    provider_name = provider.lower()
    provider_detector = {
        "goose": looks_like_provider_failure,
        "ollama": looks_like_ollama_failure,
        "gemini": looks_like_gemini_failure,
        "codex": looks_like_codex_failure,
    }.get(provider_name)
    provider_env_needles = _PROVIDER_ENV_NEEDLES.get(provider_name, ())

    if provider_detector and provider_detector(stdout, stderr):
        return "provider"
    if returncode == 0:
        return None
    if returncode == 2:
        return "configuration"
    if returncode == 124:
        return "timeout"
    if returncode == 127:
        return "missing_executable"
    if looks_like_env_failure(stderr, provider_env_needles):
        return "environment"
    return "runtime"


def build_provider_result(
    provider: str,
    returncode: int,
    stdout: str,
    stderr: str,
    *,
    model: str | None = None,
    stdout_head_len: int = 0,
    stderr_head_len: int = 0,
    project_root: str | pathlib.Path | None = None,
) -> ProviderRunResult:
    failure_kind = classify_provider_failure(
        provider,
        returncode,
        stdout,
        stderr,
    )
    status = "success" if failure_kind is None else "failure"
    
    _model = model
    if not _model:
        # Heuristic: Resolve model from config based on provider
        # We assume 'ask' role for general building
        _model = get_model_for_role(f"ask-{provider}", provider, "")
    
    engine = LeaderboardEngine(project_root)
    elo_score = engine.get_model_score(_model) if _model else 1000
        
    return ProviderRunResult(
        provider=provider,
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
        model=_model,
        elo_score=elo_score,
        stdout_head_len=stdout_head_len,
        stderr_head_len=stderr_head_len,
        status=status,
        failure_kind=failure_kind,
        needs_escalation=failure_kind == "environment",
    )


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


def validate_existing_paths(
    paths: Iterable[str],
    *,
    flag: str = "--paths",
    project_root: str | pathlib.Path | None = None,
) -> list[str]:
    root = find_project_root(project_root).resolve()
    resolved: list[str] = []
    missing: list[str] = []
    for raw in paths:
        try:
            path = resolve_repo_path(raw, project_root=root, must_exist=True, flag=flag)
            resolved.append(normalize_path_to_posix(path.relative_to(root)))
        except ValueError as exc:
            if "missing path(s)" in str(exc):
                missing.append(raw)
            else:
                raise
    if missing:
        raise ValueError(f"{flag} contains missing path(s): {', '.join(missing)}")
    return resolved


def numbered_text(text: str) -> str:
    lines = text.splitlines()
    if not lines:
        return "0001: "
    return "\n".join(f"{idx:04d}: {line}" for idx, line in enumerate(lines, start=1))


def read_corpus(paths: Iterable[str], budget_manager: TokenBudgetManager | None = None) -> str:
    """Read a list of files into a single <corpus> XML string, optionally with truncation."""
    docs: list[str] = []
    for raw_path in paths:
        path = pathlib.Path(raw_path)
        try:
            content = path.read_text(errors="replace")
            
            if budget_manager and not budget_manager.is_within_budget(content):
                # For very large files, provide a truncated version with a warning
                limit = budget_manager.char_limit // 2 # Give other files room
                content = content[:limit] + "\n... [FILE TRUNCATED FOR CONTEXT SPACE] ..."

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


def extract_all_sentinels(text: str, tags: list[str]) -> dict[str, list[str]]:
    """Extract all blocks for each tag (e.g., <<<CRITICAL>>>) from text."""
    results: dict[str, list[str]] = {}
    for tag in tags:
        begin = f"<<<{tag}>>>"
        end = f"<<<{tag}>>>"
        found = []
        current = text
        while begin in current:
            block = extract_sentinel_block(current, begin, end)
            if block is None:
                break
            found.append(block)
            # Move past the end sentinel to find more
            start_idx = current.index(begin) + len(begin)
            finish_idx = current.index(end, start_idx) + len(end)
            current = current[finish_idx:]
        if found:
            results[tag] = found
    return results


def parse_structured_tags(text: str, tag: str) -> str | None:
    """Extract content from XML-style tags using regex."""
    pattern = rf"<{tag}>(.*?)</{tag}>"
    match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else None


def extract_verification_commands(text: str) -> list[str]:
    """Extract all content from <verification_command> tags."""
    pattern = r"<verification_command>(.*?)</verification_command>"
    return [cmd.strip() for cmd in re.findall(pattern, text, re.DOTALL | re.IGNORECASE)]


@dataclass(frozen=True)
class VerificationTranscript:
    """Represents behavioral evidence for a code generation task."""
    session_id: str
    status: str # RED, GREEN, IMPROVE
    command: str
    output: str
    design_challenge: str = ""

    def render(self) -> str:
        lines = [
            f"# Verification Transcript: {self.session_id}",
            "",
            f"**Status**: {self.status}",
            "",
            "## Verification Command",
            f"```bash\n{self.command}\n```",
            "",
            "## Verification Output",
            "```text",
            self.output.strip(),
            "```",
        ]
        if self.design_challenge.strip():
            lines.extend(["", "## Design Challenge", self.design_challenge.strip()])
        return "\n".join(lines) + "\n"


class CoworkTDDAuditor:
    """Audits sessions for compliance with the TDD protocol."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)

    def audit_session(self, session_id: str) -> list[dict]:
        """Check if a session with 'task' schema has a verification transcript."""
        sessions_dir = self.root / ".cowork" / "sessions"
        note_path = sessions_dir / f"{session_id}.md"
        if not note_path.exists():
            return []

        text = note_path.read_text(encoding="utf-8")
        frontmatter, body = _split_frontmatter(text)

        if frontmatter.get("schema") != "task":
            return []

        # Check for transcript artifact
        artifacts_dir = self.root / ".cowork" / "artifacts" / session_id
        transcript_exists = any(
            f.name.startswith("verification_transcript") 
            for f in artifacts_dir.glob("*.md")
        ) if artifacts_dir.exists() else False

        if not transcript_exists:
            return [{
                "gap_type": "missing-verification-transcript",
                "severity": "critical",
                "path": str(note_path.relative_to(self.root)),
                "description": f"Session {session_id} generated code but lacks a Verification Transcript."
            }]
        return []

    def audit_all_sessions(self) -> list[dict]:
        """Audit all sessions in the vault."""
        sessions_dir = self.root / ".cowork" / "sessions"
        if not sessions_dir.exists():
            return []

        gaps = []
        registry = CoworkGapRegistry(self.root)
        for note_path in sessions_dir.glob("*.md"):
            if note_path.name == "Index.md":
                continue
            session_id = note_path.stem
            session_gaps = self.audit_session(session_id)
            for sg in session_gaps:
                registry.record_gap(
                    path=sg["path"],
                    gap_type=sg["gap_type"],
                    severity=sg["severity"],
                    session_id=session_id,
                    description=sg["description"]
                )
                gaps.append(sg)
        return gaps

    def audit_commit_drift(self, limit: int = 10) -> list[dict]:
        """Inspect recent commits for architecture changes without matching decisions."""
        try:
            # 1. Get recent commits and their changed files
            # Format: %H (hash) %ct (committer date) %s (subject)
            output = subprocess.run(
                ["git", "log", "--format=%H %ct %s", f"-n {limit}"],
                cwd=self.root, capture_output=True, text=True, check=True
            ).stdout
            
            gaps = []
            registry = CoworkGapRegistry(self.root)
            dag = CoworkConsensus(self.root)
            
            # Load all decisions to check for matching sessions/timestamps
            terminals = dag.get_terminal_decisions()
            
            for line in output.splitlines():
                if not line.strip(): continue
                parts = line.split(" ", 2)
                chash = parts[0]
                timestamp = int(parts[1])
                subject = parts[2]
                
                # Check if commit touches sensitive files
                files = subprocess.run(
                    ["git", "show", "--name-only", "--format=", chash],
                    cwd=self.root, capture_output=True, text=True, check=True
                ).stdout.splitlines()
                
                # Filter for core architectural files, excluding noise
                sensitive_files = [f for f in files if any(p in f for p in [
                    "AGENTS.md", "GEMINI.md", "coworker_lib.py", "skills/", "instructions.d/"
                ]) and "__pycache__" not in f]
                
                if not sensitive_files:
                    continue
                
                # Heuristic: does a consensus entry exist that happens near this commit?
                commit_dt = datetime.datetime.fromtimestamp(timestamp, tz=datetime.timezone.utc)
                
                matching_decision = False
                for t in terminals:
                    # Robust UTC parsing
                    ts_str = t["timestamp"]
                    if not ts_str.endswith(("Z", "+00:00")):
                        # Legacy entry was local naive. We assume it was same timezone as current machine
                        # to avoid false positives, but we normalize it to UTC for comparison.
                        local_dt = datetime.datetime.fromisoformat(ts_str)
                        t_dt = local_dt.astimezone(datetime.timezone.utc)
                    else:
                        t_dt = datetime.datetime.fromisoformat(ts_str.replace("Z", "+00:00"))

                    if abs((t_dt - commit_dt).total_seconds()) < 3600:
                        matching_decision = True
                        break
                
                if not matching_decision:
                    gap = {
                        "gap_type": "decision-not-ledgered",
                        "severity": "high",
                        "path": sensitive_files[0],
                        "description": f"Commit {chash[:8]} ('{subject}') modified sensitive files but has no matching consensus entry."
                    }
                    registry.record_gap(
                        path=gap["path"],
                        gap_type=gap["gap_type"],
                        severity=gap["severity"],
                        session_id=chash[:8],
                        description=gap["description"]
                    )
                    gaps.append(gap)
            
            return gaps
        except Exception:
            return []



class WorktreeManager:
    """Manages git worktrees for isolated agent execution."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)

    def create(self, name: str, branch: str | None = None) -> pathlib.Path:
        """Create a new git worktree. Returns the path to the worktree."""
        # Worktrees live as siblings to the main repo in a dedicated folder
        wt_root = self.root.parent / f"{self.root.name}-worktrees"
        wt_root.mkdir(exist_ok=True)
        wt_path = wt_root / name
        
        cmd = ["git", "worktree", "add", str(wt_path)]
        if branch:
            cmd.extend(["-b", branch])
            
        subprocess.run(cmd, cwd=self.root, check=True, capture_output=True)
        return wt_path

    def remove(self, name: str):
        """Remove a git worktree by name or path."""
        # Find path first if only name given
        wt_path = None
        for wt in self.list_worktrees():
            if wt["name"] == name:
                wt_path = wt["path"]
                break
        
        if not wt_path:
            # Maybe name IS the path
            wt_path = name

        subprocess.run(["git", "worktree", "remove", "--force", str(wt_path)], cwd=self.root, check=True, capture_output=True)
        # Cleanup directory if it still exists (git remove should handle this but just in case)
        if isinstance(wt_path, (str, pathlib.Path)):
            wt_path = pathlib.Path(wt_path)
        if wt_path.exists():
            safe_rmtree(wt_path, ignore_errors=True)

    def list_worktrees(self) -> list[dict[str, object]]:
        """Return a list of registered git worktrees."""
        res = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=self.root, check=True, capture_output=True, text=True)
        
        worktrees = []
        current = {}
        for line in res.stdout.splitlines():
            if line.startswith("worktree "):
                if current:
                    worktrees.append(current)
                path = pathlib.Path(line[9:].strip())
                current = {"path": path, "name": path.name}
            elif line.startswith("branch "):
                current["branch"] = line[7:].strip()
            elif line.startswith("prepared"):
                current["prepared"] = True
                
        if current:
            worktrees.append(current)
            
        # Filter out the main worktree
        return [wt for wt in worktrees if wt["path"].resolve() != self.root.resolve()]


class StagingArea:
    """Manages ephemeral patches and transcripts before integration."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)
        self.base_dir = self.root / ".cowork" / "staging"

    def _get_task_dir(self, task_id: str) -> pathlib.Path:
        task_dir = self.base_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        (task_dir / "patches").mkdir(exist_ok=True)
        (task_dir / "transcripts").mkdir(exist_ok=True)
        return task_dir

    def submit(self, task_id: str, provider: str, patch: str, transcript: str, files_touched: list[str]):
        """Record a submission from a provider."""
        task_dir = self._get_task_dir(task_id)
        
        patch_path = task_dir / "patches" / f"{provider}.patch"
        patch_path.write_text(patch, encoding="utf-8")
        
        transcript_path = task_dir / "transcripts" / f"{provider}.md"
        transcript_path.write_text(transcript, encoding="utf-8")
        
        # Update manifest.jsonl (deduplicate by provider)
        manifest_path = task_dir / "manifest.jsonl"
        entries = []
        if manifest_path.exists():
            with open(manifest_path, "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        if entry.get("provider") != provider:
                            entries.append(entry)
                    except Exception:
                        continue
        
        new_entry = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "provider": provider,
            "patch_path": normalize_path_to_posix(patch_path.relative_to(self.root)),
            "transcript_path": normalize_path_to_posix(transcript_path.relative_to(self.root)),
            "files_touched": [normalize_path_to_posix(f) for f in files_touched],
        }
        entries.append(new_entry)
        
        with open(manifest_path, "w", encoding="utf-8") as f:
            for entry in entries:
                f.write(json.dumps(entry) + "\n")

    def get_manifest(self, task_id: str) -> list[dict]:
        """Return the list of submissions for a task."""
        manifest_path = self.base_dir / task_id / "manifest.jsonl"
        if not manifest_path.exists():
            return []
        
        entries = []
        with open(manifest_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entries.append(json.loads(line))
                except Exception:
                    continue
        return entries


class ConvergenceEngine:
    """Orchestrates merging patches from staging into the main branch."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)
        self.staging = StagingArea(self.root)

    def integrate(self, task_id: str) -> dict[str, dict]:
        """Apply patches, verify, and commit results for a task using an isolated worktree."""
        manifest = self.staging.get_manifest(task_id)
        if not manifest:
            return {}

        results = {}
        manager = WorktreeManager(self.root)
        
        # 1. Create ephemeral worktree for integration
        ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        wt_name = f"conv-{task_id}-{ts}"
        branch_name = f"cowork/convergence-{task_id}"
        
        try:
            wt_path = manager.create(wt_name, branch=branch_name)
        except Exception as e:
            return {"error": {"status": "FAILED_SETUP", "error": f"Failed to create worktree: {e}"}}

        try:
            all_verified = True
            for entry in manifest:
                provider = entry["provider"]
                patch_path = self.root / entry["patch_path"]
                transcript_path = self.root / entry["transcript_path"]
                
                # A. Apply patch in worktree
                try:
                    subprocess.run(
                        ["git", "apply", "--3way", str(patch_path)],
                        cwd=wt_path, check=True, capture_output=True
                    )
                except subprocess.CalledProcessError as exc:
                    results[provider] = {"status": "FAILED_PATCH", "error": exc.stderr.decode()}
                    all_verified = False
                    continue

                # B. Re-run verification commands in worktree
                transcript_text = transcript_path.read_text(encoding="utf-8")
                commands = extract_verification_commands(transcript_text)
                
                verified = True
                for cmd in commands:
                    try:
                        rc, out, err, _, _ = run_with_preview(
                            get_shell_command(cmd), 
                            env_bundle=None,
                            preview_lines=5,
                            cwd=wt_path,
                            timeout_sec=60
                        )
                        if rc != 0:
                            verified = False
                            break
                    except Exception:
                        verified = False
                        break
                
                if verified:
                    # Stage verified changes
                    subprocess.run(["git", "add", "."], cwd=wt_path, check=True)
                    results[provider] = {"status": "VERIFIED"}
                else:
                    all_verified = False
                    results[provider] = {"status": "REJECTED"}
                    registry = CoworkGapRegistry(self.root)
                    registry.record_gap(
                        path=str(patch_path),
                        gap_type="convergence_failure",
                        severity="critical",
                        session_id=task_id,
                        description=f"Convergence verification failed for {provider} patch in isolated worktree."
                    )

            # 2. Finalize: Merge back if ALL verified
            if all_verified and results:
                # Commit all verified changes in the branch
                subprocess.run(["git", "commit", "-m", f"Verified convergence for task {task_id}"], cwd=wt_path, check=True)
                
                # Merge branch back to main
                main_branch = subprocess.run(
                    ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                    cwd=self.root, capture_output=True, text=True, check=True
                ).stdout.strip()
                
                try:
                    subprocess.run(["git", "merge", branch_name], cwd=self.root, check=True, capture_output=True)
                    for p in results:
                        results[p]["status"] = "INTEGRATED"
                except subprocess.CalledProcessError as e:
                    # Merge conflict with main branch?
                    return {"error": {"status": "MERGE_CONFLICT", "error": e.stderr.decode()}}
            
            return results

        finally:
            # 3. Cleanup: Remove worktree and ephemeral branch
            try:
                manager.remove(wt_name)
                subprocess.run(["git", "branch", "-D", branch_name], cwd=self.root, check=False, capture_output=True)
            except Exception:
                pass


class StaleFileError(Exception):
    """Raised when attempting to overwrite a file with uncommitted changes."""
    pass


@enforce_vault
def safe_file_write(path: str | pathlib.Path, content: str, project_root: str | pathlib.Path | None = None) -> None:
    """Write content to a file, aborting if the file has uncommitted git changes."""
    root = find_project_root(project_root).resolve()
    file_path = resolve_repo_path(path, project_root=root, flag="target path")

    # Check for uncommitted changes if the file exists
    if file_path.exists():
        try:
            rel_path = file_path.relative_to(root)
            res = subprocess.run(
                ["git", "status", "--porcelain", str(rel_path)],
                cwd=root,
                capture_output=True,
                text=True,
                check=True
            )
            if res.stdout.strip():
                raise StaleFileError(f"Cannot overwrite {rel_path}: file has uncommitted changes.")
        except subprocess.CalledProcessError:
            # git command failed, assume it's not safe or not tracked, proceed with caution or fail?
            # If it's not a git repo, or file is untracked, status might fail or be empty.
            # actually if untracked, it will show as '??', which is caught by stdout check.
            pass

    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")


def check_similarity(text1: str, text2: str) -> float:
    """Calculate a simple similarity ratio between two strings."""
    if not text1 or not text2:
        return 0.0
    import difflib
    return difflib.SequenceMatcher(None, text1, text2).ratio()


def format_result_section(name: str, rc: int, out: str, err: str, failure_kind: str | None = None) -> str:
    """Format the results of a coworker run into a structured text block."""
    status = "success" if rc == 0 and failure_kind is None else "failure"
    header = f"[status={status} exit_code={rc}]"
    if failure_kind:
        header = f"{header} [failure_kind={failure_kind}]"
    parts = [f"=== {name} ===", header]
    
    out_clean = strip_thought_blocks(out)
    if out_clean.strip():
        parts.append(out_clean.rstrip())
    else:
        parts.append("[no stdout]")
        
    if rc != 0 and err.strip():
        parts.append(f"--- {name} STDERR ---")
        parts.append(err.rstrip())
    return "\n".join(parts)


def write_atomic_turn(room_dir: pathlib.Path, agent_name: str, content: str, turn_number: int) -> pathlib.Path:
    """Write a turn file atomically using a temp file and rename."""
    filename = f"{turn_number:03d}_{agent_name}.md"
    target_path = room_dir / filename
    temp_path = room_dir / f"{filename}.tmp"
    
    # Wrap in turn metadata
    wrapped_content = (
        f"<!-- {filename} -->\n"
        f"<turn seq='{turn_number:03d}' agent='{agent_name}' timestamp='{datetime.datetime.now(datetime.timezone.utc).isoformat()}'>\n"
        f"{content}\n"
        f"</turn>\n"
    )
    
    temp_path.write_text(wrapped_content, encoding="utf-8")
    os.rename(temp_path, target_path)
    return target_path


def read_room_state(room_dir: pathlib.Path) -> str:
    """Read all turn files in a room and return them as a formatted corpus."""
    if not room_dir.exists():
        return ""
    
    # Sort files by name to ensure turn order
    turn_files = sorted([f for f in room_dir.glob("*.md") if not f.name.endswith(".tmp")])
    if not turn_files:
        return ""
        
    return read_corpus([str(f) for f in turn_files])


class SwarmOrchestrator:
    """Orchestrate multi-provider execution with configurable topologies.

    Topologies:
      - flat:   Parallel execution, independent results (default brainstorm).
      - star:   Parallel leaf execution, then sequential synthesizer turn.
      - mesh:   Sequential turns where each provider sees prior room context.
    """

    def __init__(
        self,
        providers: list[str],
        topology: str,
        room_dir: pathlib.Path,
        task_scripts: pathlib.Path,
        timeout_sec: int = 180,
        preview_lines: int = 10,
        max_parallel: int = 2,
        synthesizer: str | None = None,
        rounds: int = 1,
        master_provider: str | None = None,
        use_worktrees: bool = False,
        auto_swarm: bool = False,
    ):
        if topology not in ("flat", "star", "mesh"):
            raise ValueError(f"Unknown topology: {topology}")
        
        self.root = find_project_root()
        self.providers = providers
        if auto_swarm:
            self.providers = self._resolve_auto_swarm(room_dir)

        if not self.providers:
            raise ValueError("At least one provider is required")

        self.topology = topology
        self.room_dir = room_dir
        self.task_scripts = task_scripts
        self.timeout_sec = timeout_sec
        self.preview_lines = preview_lines
        self.max_parallel = max_parallel
        self.rounds = rounds
        self.use_worktrees = use_worktrees
        self.print_lock = threading.Lock()
        self.global_seq = 1

        # Resolve Master Agent
        if master_provider:
            self.master_provider = master_provider
        else:
            config = load_config(self.root)
            self.master_provider = str(config.get("master", "gemini"))
            
        self.synthesizer = synthesizer if synthesizer != "master" else self.master_provider
        if not self.synthesizer:
            self.synthesizer = self.master_provider

        self._script_map = {
            "opencode": "ask-opencode.py",
            "goose": "ask-goose.py",
            "ollama": "ask-ollama.py",
            "gemini": "ask-gemini.py",
            "codex": "ask-codex.py",
        }
        # Explicitly map 'master' and 'synthesizer' to their resolved scripts
        self._script_map["master"] = self._script_map.get(self.master_provider, "ask-gemini.py")
        self._script_map["synthesizer"] = self._script_map.get(self.synthesizer, "ask-gemini.py")

    def _resolve_auto_swarm(self, room_dir: pathlib.Path) -> list[str]:
        """Auto-select the best providers using the leaderboard."""
        # Note: room_dir.parent.parent is the project root (.cowork/)
        engine = LeaderboardEngine(room_dir.parent.parent.parent)
        local_discovery = engine.discover_local_models()
        
        # Get best model for each provider family
        best_per_family = []
        for provider, models in local_discovery.items():
            if not models: continue
            scores = [(m, engine.get_model_score(m)) for m in models]
            scores.sort(key=lambda x: x[1], reverse=True)
            best_per_family.append((provider, scores[0][0], scores[0][1]))
        
        # Sort all families by their best model score
        best_per_family.sort(key=lambda x: x[2], reverse=True)
        
        # Take the top 2 divergent providers
        auto_providers = [x[0] for x in best_per_family[:2]]
        print(f"[AUTO-SWARM] Selected most capable reasoners: {', '.join(auto_providers)}", file=sys.stderr)
        return auto_providers

    def _helper_path(self, name: str) -> str:
        return str(self.task_scripts / self._script_map[name])

    def _run_single(
        self,
        name: str,
        instruction: str,
        paths: list[str],
        autonomous_context: str = "",
        env_bundle: EnvBundle | None = None,
        cwd: str | pathlib.Path | None = None,
    ) -> tuple[str, int, str, str]:
        """Execute one provider turn and persist to room if successful."""
        helper = self._helper_path(name)
        room_context = read_room_state(self.room_dir)
        prompt_parts: list[str] = []
        if room_context:
            prompt_parts.append(f"Room context:\n{room_context}")
        if autonomous_context:
            prompt_parts.append(autonomous_context)
        prompt_parts.append(instruction)

        prompt = "\n\n".join(prompt_parts)

        cmd = [
            "python3", helper,
            "--paths", *paths,
            "--question", prompt,
            "--timeout-sec", str(self.timeout_sec),
            "--preview-lines", str(self.preview_lines),
        ]
        if autonomous_context:
            cmd.extend(["--autonomous-context", autonomous_context])

        # Inject session ID into coworker environment
        _env = env_bundle.env if env_bundle else os.environ.copy()
        _env["COWORK_SESSION_ID"] = self.room_dir.name

        _cwd = cwd or os.getcwd()

        try:
            rc, out, err, _, _ = run_with_preview(
                cmd,
                env_bundle=EnvBundle(base_dir=pathlib.Path(tempfile.mkdtemp()), env=_env) if not env_bundle else env_bundle,
                timeout_sec=self.timeout_sec,
                preview_lines=self.preview_lines,
                cwd=_cwd,
                print_lock=self.print_lock,
                stdout_preview_label=f"[{name}] ",
                wait_banner=WAIT_BANNER,
            )
        except subprocess.TimeoutExpired:
            return name, 124, "", f"[TIMEOUT ERROR: {name.lower()} did not return within {self.timeout_sec} seconds.]"

        if rc == 0:
            write_atomic_turn(self.room_dir, name, out, self.global_seq)
            self.global_seq += 1
        return name, rc, out, err

    def run(
        self,
        instruction: str,
        paths: list[str],
        autonomous_context: str = "",
        synthesis_prompt: str | None = None,
    ) -> dict[str, tuple[int, str, str]]:
        """Dispatch based on selected topology, optionally using isolated worktrees."""
        # 1. Setup worktrees if requested
        provider_cwds = {}
        wt_manager = None
        if self.use_worktrees:
            wt_manager = WorktreeManager(self.root)
            for provider in self.providers:
                # Use a unique branch name for each provider's worktree
                ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
                # Ensure name is unique to avoid collision with existing worktrees
                wt_name = f"swarm-{provider}-{os.getpid()}"
                branch_name = f"coworker/{wt_name}"
                try:
                    wt_path = wt_manager.create(wt_name, branch=branch_name)
                    provider_cwds[provider] = wt_path
                except Exception as e:
                    print(f"[WARNING: failed to create worktree for {provider}: {e}. Falling back to main repo.]", file=sys.stderr)
            
            # Synthesizer also needs a worktree if it's not one of the parallel ones
            if self.topology == "star" and self.synthesizer not in provider_cwds:
                wt_name = f"swarm-{self.synthesizer}-{os.getpid()}"
                try:
                    wt_path = wt_manager.create(wt_name, branch=f"coworker/{wt_name}")
                    provider_cwds[self.synthesizer] = wt_path
                except Exception:
                    pass

        try:
            if self.topology == "flat":
                return self.run_flat(instruction, paths, autonomous_context, provider_cwds)
            elif self.topology == "star":
                return self.run_star(instruction, paths, autonomous_context, synthesis_prompt, provider_cwds)
            elif self.topology == "mesh":
                return self.run_mesh(instruction, paths, autonomous_context, provider_cwds)
            else:
                raise ValueError(f"Unsupported topology: {self.topology}")
        finally:
            # 2. Cleanup worktrees
            if wt_manager:
                for name, wt_path in provider_cwds.items():
                    try:
                        wt_manager.remove(wt_path.name)
                    except Exception as e:
                        print(f"[WARNING: failed to remove worktree {wt_path.name}: {e}]", file=sys.stderr)

    def run_flat(
        self,
        instruction: str,
        paths: list[str],
        autonomous_context: str = "",
        provider_cwds: dict[str, pathlib.Path] | None = None,
    ) -> dict[str, tuple[int, str, str]]:
        """Parallel execution without room cross-talk."""
        results: dict[str, tuple[int, str, str]] = {}
        _cwds = provider_cwds or {}

        if len(self.providers) > 1 and self.max_parallel > 1:
            with ThreadPoolExecutor(max_workers=min(self.max_parallel, len(self.providers))) as executor:
                futures = {
                    executor.submit(self._run_single, name, instruction, paths, autonomous_context, None, _cwds.get(name)): name
                    for name in self.providers
                }
                for future in futures:
                    name, rc, out, err = future.result()
                    results[name] = (rc, out, err)
        else:
            for name in self.providers:
                name, rc, out, err = self._run_single(name, instruction, paths, autonomous_context, None, _cwds.get(name))
                results[name] = (rc, out, err)
        return results

    def run_star(
        self,
        instruction: str,
        paths: list[str],
        autonomous_context: str = "",
        synthesis_prompt: str | None = None,
        provider_cwds: dict[str, pathlib.Path] | None = None,
    ) -> dict[str, tuple[int, str, str]]:
        """Parallel leaf execution, then synthesizer turn with room context."""
        _cwds = provider_cwds or {}
        
        # 1. Run leaves (everyone except the synthesizer)
        leaf_providers = [p for p in self.providers if p != self.synthesizer]
        results = {}
        
        if leaf_providers:
            if len(leaf_providers) > 1 and self.max_parallel > 1:
                with ThreadPoolExecutor(max_workers=min(self.max_parallel, len(leaf_providers))) as executor:
                    futures = {
                        executor.submit(self._run_single, name, instruction, paths, autonomous_context, None, _cwds.get(name)): name
                        for name in leaf_providers
                    }
                    for future in futures:
                        name, rc, out, err = future.result()
                        results[name] = (rc, out, err)
            else:
                for name in leaf_providers:
                    name, rc, out, err = self._run_single(name, instruction, paths, autonomous_context, None, _cwds.get(name))
                    results[name] = (rc, out, err)

        if any(rc != 0 for rc, _, _ in results.values()):
            return results

        # 2. Sequential Synthesis
        synth_instruction = synthesis_prompt or (
            f"Review the results from your leaf coworkers in the room_context.\n\n"
            f"Original Task: {instruction}\n\n"
            "Synthesize the consensus or highlight the key points of disagreement."
        )
        name, rc, out, err = self._run_single(
            self.synthesizer, synth_instruction, paths, autonomous_context, None, _cwds.get(self.synthesizer)
        )
        results[self.synthesizer] = (rc, out, err)
        return results

    def run_mesh(
        self,
        instruction: str,
        paths: list[str],
        autonomous_context: str = "",
        provider_cwds: dict[str, pathlib.Path] | None = None,
    ) -> dict[str, tuple[int, str, str]]:
        """Sequential rounds where each provider sees all prior turns."""
        results: dict[str, tuple[int, str, str]] = {}
        _cwds = provider_cwds or {}
        
        for r in range(1, self.rounds + 1):
            for name in self.providers:
                round_instruction = (
                    f"{instruction}\n\n"
                    f"(Mesh round {r}/{self.rounds}) "
                    "Review prior room context and refine or disagree as needed."
                )
                n, rc, out, err = self._run_single(name, round_instruction, paths, autonomous_context, None, _cwds.get(name))
                results[n] = (rc, out, err)
                if rc != 0:
                    return results
        return results


def write_support_file(base_dir: pathlib.Path, filename: str, content: str) -> pathlib.Path:
    """Write a support file for provider attachment inside a wrapper temp dir."""
    path = base_dir / filename
    path.write_text(content, encoding="utf-8")
    return path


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
    stdin_text: str | None = None,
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
        stdin=subprocess.PIPE if stdin_text is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env_bundle.env if env_bundle else os.environ.copy(),
        cwd=str(cwd) if cwd else None,
        **get_subprocess_platform_flags(),
    )

    if stdin_text is not None:
        def _write_stdin():
            try:
                proc.stdin.write(stdin_text)
                proc.stdin.flush()
                proc.stdin.close()
            except Exception:
                pass
        threading.Thread(target=_write_stdin, daemon=True).start()

    previous_handlers: dict[int, object] = {}

    def _signal_handler(signum: int, frame: object) -> None:
        _kill_child(proc)
        raise KeyboardInterrupt

    # Signal handlers only work in the main thread
    is_main_thread = threading.current_thread() is threading.main_thread()
    if is_main_thread:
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
        
        while selector.get_map():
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

            # Industrial Polling: Use a small timeout to remain responsive to signals/timeouts
            # but allow instant data processing when it arrives.
            events = selector.select(timeout=0.1)
            
            if not events:
                if proc.poll() is not None:
                    break
                continue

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
                    if shown_lines < preview_lines:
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
                    if shown_lines < preview_lines:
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

        proc.wait()
        out_total = "".join(out_head)
        err_total = "".join(err_head)
        return proc.returncode, out_total, err_total, len(out_total), len(err_total)
    except KeyboardInterrupt:
        _kill_child(proc)
        raise
    finally:
        if is_main_thread:
            for signum, handler in previous_handlers.items():
                signal.signal(signum, handler)
        if env_bundle:
            safe_rmtree(env_bundle.base_dir, ignore_errors=True)


class CoworkRetrospective:
    """Mines gaps and sessions for failure patterns to enable self-learning."""

    def __init__(self, project_root: str | pathlib.Path | None = None):
        self.root = find_project_root(project_root)
        self.gaps_path = self.root / ".cowork" / "gaps.jsonl"

    def mine_failure_patterns(self) -> dict[str, dict]:
        """Aggregate gaps by type and provider to identify recurring issues."""
        if not self.gaps_path.exists():
            return {}

        patterns = defaultdict(lambda: defaultdict(lambda: {"count": 0, "sessions": set()}))
        
        with open(self.gaps_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                    gap_type = entry.get("gap_type", "unknown")
                    session_id = entry.get("session", "unknown")
                    
                    # Try to resolve provider from session if not in gap
                    provider = entry.get("provider")
                    if not provider:
                        # Heuristic: extract from session ID (e.g. 2026-05-10-task-gemini-...)
                        # Session IDs typically follow: YYYY-MM-DD-HHMM-schema-hash or similar
                        # But in tests we use 2026-05-10-task-codex-0
                        parts = session_id.split("-")
                        for p in ("gemini", "ollama", "goose", "opencode", "codex"):
                            if p in parts:
                                provider = p
                                break
                    
                    if not provider: provider = "unknown"
                    
                    patterns[gap_type][provider]["count"] += 1
                    patterns[gap_type][provider]["sessions"].add(session_id)
                except Exception:
                    continue
        
        # Convert sets to sorted lists for JSON/Markdown compatibility
        results = {}
        for gt, providers in patterns.items():
            results[gt] = {}
            for p, data in providers.items():
                results[gt][p] = {
                    "count": data["count"],
                    "sessions": sorted(list(data["sessions"]))
                }
        return results

    def analyze_and_propose(self, threshold: int = 2) -> list[pathlib.Path]:
        """Analyze failure patterns and use an agent to propose corrections."""
        patterns = self.mine_failure_patterns()
        proposed = []
        
        for gap_type, providers in patterns.items():
            for provider, data in providers.items():
                if data["count"] >= threshold:
                    # We found a pattern worth correcting
                    instruction = self._generate_instruction(gap_type, provider, data)
                    if instruction:
                        path = self.propose_correction(
                            pattern_id=f"{provider}-{gap_type}",
                            instruction=instruction,
                            source_sessions=data["sessions"]
                        )
                        if path:
                            proposed.append(path)
        return proposed

    def _generate_instruction(self, gap_type: str, provider: str, data: dict) -> str | None:
        """Use an agent (prefer Codex) to formulate a behavioral rule from failure data."""
        # Note: In a real run, this would call ask-codex.py or similar.
        # For Move 1 MVP, we use hardcoded heuristics for common patterns
        # and fallback to a simple prompt if needed.
        
        heuristics = {
            "timeout": f"For {provider} analysis tasks, always ensure --timeout-sec is set to at least 600 seconds to allow for deep reasoning.",
            "missing-verification-transcript": f"When using {provider} for generation tasks, you MUST include a <verification_command> block in your output to satisfy the TDD protocol.",
            "convergence_failure": f"Avoid large, monolithic changes with {provider}. Prefer smaller, incremental patches to reduce convergence risk."
        }
        
        return heuristics.get(gap_type)

    def propose_correction(self, pattern_id: str, instruction: str, source_sessions: list[str]) -> pathlib.Path | None:
        """Create a new instruction fragment in .cowork/instructions.d/."""
        instr_dir = self.root / ".cowork" / "instructions.d"
        instr_dir.mkdir(exist_ok=True)
        
        # Deduplication check
        for existing in instr_dir.glob("*.md"):
            try:
                text = existing.read_text(encoding="utf-8")
                if instruction in text or check_similarity(instruction, text) > 0.8:
                    return None # Already exists
            except Exception:
                continue

        filename = f"{pattern_id}.md"
        path = instr_dir / filename
        
        content = {
            "id": pattern_id,
            "schema": "instruction",
            "title": f"Learned Correction: {pattern_id}",
            "status": "candidate",
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "source_sessions": source_sessions,
            "tags": ["self-learning", "correction"]
        }
        
        note_text = _render_frontmatter(content) + f"\n{instruction}\n"
        path.write_text(note_text, encoding="utf-8")
        return path


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    path: str | None = None

    def render(self) -> str:
        if self.path:
            return f"[{self.code}] {self.path}: {self.message}"
        return f"[{self.code}] {self.message}"


class CoworkValidator:
    """Proactively validates staged changes against project integrity rules."""

    def __init__(self, project_root: str | pathlib.Path | None = None) -> None:
        self.root = find_project_root(project_root)

    def get_staged_files(self) -> list[str]:
        """Return a list of files currently staged for commit."""
        try:
            output = subprocess.run(
                ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
                cwd=self.root, check=True, capture_output=True, text=True
            ).stdout
            return [line.strip() for line in output.splitlines() if line.strip()]
        except Exception:
            return []

    def validate_staged(self) -> list[ValidationIssue]:
        """Run all integrity checks on staged files."""
        staged_files = self.get_staged_files()
        if not staged_files:
            return []

        issues: list[ValidationIssue] = []
        issues.extend(self._check_consensus_mismatch(staged_files))
        issues.extend(self._check_consensus_integrity(staged_files))
        issues.extend(self._check_frontmatter_schema(staged_files))
        issues.extend(self._check_missing_tdd_transcript(staged_files))
        issues.extend(self._check_stale_staged_files(staged_files))
        return issues

    def _check_consensus_integrity(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        """Verify Merkle hashes and fork status of staged consensus notes."""
        issues: list[ValidationIssue] = []
        dag = CoworkConsensus(self.root)
        
        for path in staged_files:
            if not path.startswith(".cowork/consensus/"):
                continue
            if not path.endswith(".md"):
                continue
                
            full_path = self.root / path
            if not full_path.exists(): continue
            
            # Load the note and find its ledger entry
            note_id = pathlib.Path(path).stem
            ledger_entries = [e for e in _load_consensus_entries(self.root) if e["id"] == note_id]
            if not ledger_entries: continue
            
            entry = ledger_entries[-1] # Check the latest one
            ehash = entry.get("entry_hash")
            
            # 1. Verify Entry Hash
            if ehash and compute_merkle_hash(entry) != ehash:
                issues.append(ValidationIssue(
                    code="merkle-violation", path=path,
                    message=f"Computed hash does not match entry_hash metadata."
                ))
            
            # 2. Verify Parent hashes exist in local ledger
            for phash in entry.get("parent_hashes", []):
                if phash not in dag._nodes:
                    issues.append(ValidationIssue(
                        code="broken-lineage", path=path,
                        message=f"Parent hash {phash[:8]}... is missing from the local vault."
                    ))
            
            # 3. Detect unresolved forks (Split-Brain)
            if note_id in dag._id_to_hashes and len(dag._id_to_hashes[note_id]) > 1:
                # Check if this node is one of multiple terminals for this ID
                terminals = [t for t in dag.get_terminal_decisions() if t["id"] == note_id]
                if len(terminals) > 1:
                    issues.append(ValidationIssue(
                        code="split-brain-conflict", path=path,
                        message=f"Decision ID {note_id} has multiple terminal forks. Commit a merge decision to resolve."
                    ))
                    
        return issues

    def _check_consensus_mismatch(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for path in staged_files:
            if not path.startswith(".cowork/consensus/"):
                continue
            if not path.endswith(".md"):
                continue
            
            note_id = pathlib.Path(path).stem
            if not validate_consensus_note_against_ledger(note_id, self.root):
                issues.append(ValidationIssue(
                    code="consensus-mismatch",
                    path=path,
                    message="Consensus note does not match the append-only ledger."
                ))
        return issues

    def _check_frontmatter_schema(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for path in staged_files:
            if not path.endswith(".md"):
                continue
            
            full_path = self.root / path
            if not full_path.exists():
                continue
                
            text = full_path.read_text(encoding="utf-8")
            if text.startswith("---\n"):
                try:
                    fm, _ = _split_frontmatter(text)
                    required = ["id", "schema"]
                    # Profiles have stricter requirements
                    if "profiles/" in path:
                        required.extend(["name", "models"])
                        
                    missing = [k for k in required if k not in fm]
                    if missing:
                        issues.append(ValidationIssue(
                            code="frontmatter-schema",
                            path=path,
                            message=f"Missing required keys: {', '.join(missing)}"
                        ))
                except Exception as e:
                    issues.append(ValidationIssue(
                        code="frontmatter-schema",
                        path=path,
                        message=f"Failed to parse frontmatter: {e}"
                    ))
        return issues

    def _check_missing_tdd_transcript(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for path in staged_files:
            if not path.startswith(".cowork/sessions/"):
                continue
            if not path.endswith(".md"):
                continue
            
            full_path = self.root / path
            text = full_path.read_text(encoding="utf-8")
            fm, _ = _split_frontmatter(text)
            
            if fm.get("schema") == "task":
                session_id = pathlib.Path(path).stem
                # Check for transcript artifact
                art_dir = self.root / ".cowork" / "artifacts" / session_id
                transcript_exists = any(f.name.startswith("verification_transcript") for f in art_dir.glob("*.md")) if art_dir.exists() else False
                
                if not transcript_exists:
                    issues.append(ValidationIssue(
                        code="missing-tdd-transcript",
                        path=path,
                        message="Missing Verification Transcript for task session."
                    ))
        return issues

    def _check_stale_staged_files(self, staged_files: Iterable[str]) -> list[ValidationIssue]:
        """Check if staged files have been modified in the working tree."""
        try:
            unstaged_output = subprocess.run(
                ["git", "diff", "--name-only"],
                cwd=self.root, check=True, capture_output=True, text=True
            ).stdout
            unstaged = {line.strip() for line in unstaged_output.splitlines() if line.strip()}
            stale = sorted(path for path in staged_files if path in unstaged)
            return [
                ValidationIssue(
                    code="stale-staged-files",
                    path=path,
                    message="Stale file: has unstaged modifications after staging. Restage before commit."
                )
                for path in stale
            ]
        except Exception:
            return []


def install_precommit_hook(project_root: str | pathlib.Path | None = None) -> None:
    """Install the Coworker pre-commit hook into the project's .git/hooks."""
    root = find_project_root(project_root)
    hooks_dir = root / ".git" / "hooks"
    if not hooks_dir.exists():
        return

    hook_path = hooks_dir / "pre-commit"
    hook_body = f"""#!/usr/bin/env bash
# coworker-skill pre-commit hook
set -euo pipefail

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [ -z "${{repo_root}}" ]; then
  echo "pre-commit: unable to resolve git repository root" >&2
  exit 1
fi

# Prefer a repo-local venv, then pyenv's selected interpreter, then PATH python3.
python_cmd=""
if [ -x "${{repo_root}}/.venv/bin/python" ]; then
  python_cmd="${{repo_root}}/.venv/bin/python"
elif command -v pyenv >/dev/null 2>&1; then
  pyenv_python="$(pyenv which python3 2>/dev/null || true)"
  if [ -n "${{pyenv_python}}" ] && [ -x "${{pyenv_python}}" ]; then
    python_cmd="${{pyenv_python}}"
  fi
fi

if [ -z "${{python_cmd}}" ] && command -v python3 >/dev/null 2>&1; then
  python_cmd="$(command -v python3)"
fi

if [ -z "${{python_cmd}}" ]; then
  echo "pre-commit: no usable Python interpreter found for coworker validation" >&2
  exit 1
fi

# Delegate to the coworker-worker CLI
"${{python_cmd}}" "${{repo_root}}/skills/coworker-main/scripts/coworker-worker.py" validate --staged
"""
    hook_path.write_text(hook_body, encoding="utf-8")
    mode = hook_path.stat().st_mode
    hook_path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
