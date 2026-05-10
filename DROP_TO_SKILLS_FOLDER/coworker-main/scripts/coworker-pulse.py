#!/usr/bin/env python3

from __future__ import annotations

import argparse
import inspect
import json
import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

try:
    from coworker_lib import CoworkConsensus, CoworkGapRegistry, VaultWatchdog  # type: ignore
except ImportError:
    # Fallback for direct execution if lib not in path
    sys.path.insert(0, str(SCRIPT_DIR))
    from coworker_lib import CoworkConsensus, CoworkGapRegistry, VaultWatchdog

# ANSI Colors
ANSI_RESET = "\x1b[0m"
ANSI_GREEN = "\x1b[32m"
ANSI_RED = "\x1b[31m"
ANSI_CYAN = "\x1b[36m"

SPARK_CHARS = " ▂▃▄▅▆▇█"
TERMINAL_STATES = {"terminal", "resolved", "closed", "done", "accepted", "complete", "completed"}
OPEN_STATES = {"open", "active", "pending", "todo", "in_progress", "blocked", "stale"}


@dataclass
class PulseSnapshot:
    terminal_decisions_count: int
    terminal_decisions_sparkline: str
    open_gaps_count: int
    open_gaps_sparkline: str
    worker_heartbeat_age_seconds: int | None
    worker_heartbeat_age: str
    worker_heartbeat_emoji: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "terminal_decisions": {
                "count": self.terminal_decisions_count,
                "sparkline": self.terminal_decisions_sparkline,
            },
            "open_gaps": {
                "count": self.open_gaps_count,
                "sparkline": self.open_gaps_sparkline,
            },
            "worker_heartbeat": {
                "age_seconds": self.worker_heartbeat_age_seconds,
                "age": self.worker_heartbeat_age,
                "emoji": self.worker_heartbeat_emoji,
            },
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize coworker vault health.")
    parser.add_argument("--watch", action="store_true", help="Refresh continuously.")
    parser.add_argument("--interval", type=float, default=5.0, help="Watch refresh interval in seconds.")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    
    # Resolve project root
    from coworker_lib import find_project_root
    project_root = find_project_root()
    vault_root = project_root / ".cowork"

    consensus = CoworkConsensus(project_root)
    gaps = CoworkGapRegistry(project_root)
    watchdog = VaultWatchdog(vault_root / "gaps.jsonl")

    if args.watch:
        return watch_loop(consensus, gaps, watchdog, project_root, args.interval, args.json)

    snapshot = build_snapshot(consensus, gaps, watchdog, project_root)
    print(render_snapshot(snapshot, args.json))
    return 0


def watch_loop(
    consensus: Any,
    gaps: Any,
    watchdog: Any,
    project_root: Path,
    interval: float,
    as_json: bool,
) -> int:
    try:
        while True:
            snapshot = build_snapshot(consensus, gaps, watchdog, project_root)
            if not as_json:
                sys.stdout.write("\x1b[2J\x1b[H")
            print(render_snapshot(snapshot, as_json), flush=True)
            time.sleep(max(interval, 0.1))
    except KeyboardInterrupt:
        return 0


def build_snapshot(consensus: Any, gaps: Any, watchdog: Any, project_root: Path) -> PulseSnapshot:
    terminal_decisions = consensus.get_terminal_decisions()
    open_gaps = [g for g in gaps.get_all_gaps() if g.get("status") == "open"]
    
    # Get heartbeat age
    snap = watchdog.snapshot()
    heartbeat_age = None
    if snap:
        last_ts = max(snap.values())
        heartbeat_age = int(time.time() - last_ts)

    return PulseSnapshot(
        terminal_decisions_count=len(terminal_decisions),
        terminal_decisions_sparkline=build_daily_sparkline(terminal_decisions),
        open_gaps_count=len(open_gaps),
        open_gaps_sparkline=build_daily_sparkline(open_gaps),
        worker_heartbeat_age_seconds=heartbeat_age,
        worker_heartbeat_age=format_age(heartbeat_age),
        worker_heartbeat_emoji=heartbeat_emoji(heartbeat_age),
    )


def render_snapshot(snapshot: PulseSnapshot, as_json: bool) -> str:
    if as_json:
        return json.dumps(snapshot.to_dict(), ensure_ascii=False, indent=2)

    terminal_count_str = (
        f"{ANSI_GREEN}{snapshot.terminal_decisions_count}{ANSI_RESET}"
        if snapshot.terminal_decisions_count > 0
        else str(snapshot.terminal_decisions_count)
    )
    open_gaps_count_str = (
        f"{ANSI_RED}{snapshot.open_gaps_count}{ANSI_RESET}"
        if snapshot.open_gaps_count > 0
        else str(snapshot.open_gaps_count)
    )

    return (
        f"{ANSI_CYAN}═══ COWORK VAULT PULSE ═══{ANSI_RESET}\n\n"
        f"  ◉ TERMINAL DECISIONS: {terminal_count_str.ljust(4)} {snapshot.terminal_decisions_sparkline}\n"
        f"  ◉ OPEN GAPS:          {open_gaps_count_str.ljust(4)} {snapshot.open_gaps_sparkline}\n"
        f"  ◉ WORKER HEARTBEAT:   {snapshot.worker_heartbeat_age.ljust(8)} {snapshot.worker_heartbeat_emoji}"
    )


def build_daily_sparkline(items: list[Any], width: int = 14) -> str:
    if not items:
        return SPARK_CHARS[0] * width

    now = datetime.now(timezone.utc)
    buckets = [0] * width
    start_date = (now - timedelta(days=width - 1)).date()

    for item in items:
        ts_str = item.get("timestamp") or item.get("created_at")
        if not ts_str:
            continue
        try:
            dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            days_ago = (dt.date() - start_date).days
            if 0 <= days_ago < width:
                buckets[days_ago] += 1
        except Exception:
            continue

    return sparkline(buckets)


def sparkline(values: list[int]) -> str:
    if not values:
        return ""
    maximum = max(values)
    if maximum <= 0:
        return SPARK_CHARS[0] * len(values)
    return "".join(SPARK_CHARS[min((value * (len(SPARK_CHARS) - 1)) // maximum, len(SPARK_CHARS) - 1)] for value in values)


def format_age(age_seconds: int | None) -> str:
    if age_seconds is None:
        return "unknown"
    if age_seconds < 60:
        return f"{age_seconds}s"
    if age_seconds < 3600:
        return f"{age_seconds // 60}m"
    if age_seconds < 86400:
        return f"{age_seconds // 3600}h"
    return f"{age_seconds // 86400}d"


def heartbeat_emoji(age_seconds: int | None) -> str:
    if age_seconds is None:
        return "⚪"
    if age_seconds <= 300:
        return "🟢"
    if age_seconds <= 1800:
        return "🟡"
    return "🔴"


if __name__ == "__main__":
    raise SystemExit(main())
