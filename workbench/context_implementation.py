<<<FILE_CONTENT_BEGIN>>>
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Iterable, Mapping, Sequence


TURN_BLOCK_RE = re.compile(r"(?s)<turn\b[^>]*>.*?</turn>")
CONSENSUS_PRIORITY_HINTS = ("consensus", "decision", "decide", "vision", "profile")


class TokenBudgetManager:
    CHARS_PER_TOKEN = 4

    def __init__(self, max_tokens: int, chars_per_token: int | None = None) -> None:
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")
        self.max_tokens = max_tokens
        self.chars_per_token = chars_per_token or self.CHARS_PER_TOKEN
        self.max_chars = max_tokens * self.chars_per_token

    def estimate_tokens(self, text: str) -> int:
        if not text:
            return 0
        return math.ceil(len(text) / self.chars_per_token)

    def is_within_budget(self, text: str) -> bool:
        return len(text) <= self.max_chars

    def truncate_blocks(self, blocks: Sequence[Mapping[str, str]]) -> str:
        high_blocks = [block for block in blocks if block.get("priority", "LOW").upper() == "HIGH"]
        low_blocks = [block for block in blocks if block.get("priority", "LOW").upper() != "HIGH"]

        kept_parts: list[str] = []
        remaining = self.max_chars

        for group in (high_blocks, low_blocks):
            for block in group:
                block_text = block.get("text", "")
                if not block_text or remaining <= 0:
                    continue
                if len(block_text) <= remaining:
                    kept_parts.append(block_text)
                    remaining -= len(block_text)
                    continue
                truncated = self._truncate_block_text(block_text, remaining)
                if truncated:
                    kept_parts.append(truncated)
                    remaining = 0
                break
            if remaining <= 0:
                break

        return "".join(kept_parts)

    def truncate_turns(self, text: str) -> str:
        if self.is_within_budget(text):
            return text

        matches = list(TURN_BLOCK_RE.finditer(text))
        if not matches:
            return self._truncate_plain_text(text, self.max_chars)

        prefix = text[: matches[0].start()]
        suffix = text[matches[-1].end() :]
        turns = [match.group(0) for match in matches]

        kept_turns: list[str] = []
        remaining = self.max_chars

        wrapper_cost = len(prefix) + len(suffix)
        keep_wrappers = wrapper_cost <= remaining and self._wrappers_are_balanced(prefix, suffix)
        if keep_wrappers:
            remaining -= wrapper_cost

        for turn in reversed(turns):
            if len(turn) <= remaining:
                kept_turns.append(turn)
                remaining -= len(turn)
                continue
            break

        kept_turns.reverse()

        if not kept_turns:
            smallest_tail = self._truncate_plain_text(turns[-1], self.max_chars)
            if smallest_tail.startswith("<turn") and smallest_tail.endswith("</turn>"):
                return smallest_tail
            return turns[-1] if len(turns[-1]) <= self.max_chars else ""

        if keep_wrappers:
            return prefix + "".join(kept_turns) + suffix
        return "".join(kept_turns)

    def _truncate_block_text(self, text: str, remaining: int) -> str:
        if remaining <= 0:
            return ""
        if len(text) <= remaining:
            return text
        turn_limited = self.truncate_turns(text)
        if turn_limited and len(turn_limited) <= remaining:
            return turn_limited
        return self._truncate_plain_text(text, remaining)

    @staticmethod
    def _truncate_plain_text(text: str, max_chars: int) -> str:
        if max_chars <= 0:
            return ""
        if len(text) <= max_chars:
            return text
        if max_chars <= 3:
            return text[-max_chars:]
        return "..." + text[-(max_chars - 3) :]

    @staticmethod
    def _wrappers_are_balanced(prefix: str, suffix: str) -> bool:
        if not prefix.strip() and not suffix.strip():
            return False
        open_tags = re.findall(r"<([A-Za-z_][\w:.-]*)(?:\s[^>]*)?>", prefix)
        close_tags = re.findall(r"</([A-Za-z_][\w:.-]*)>", suffix)
        if not open_tags or not close_tags:
            return False
        return open_tags[-1] == close_tags[0]


def read_corpus(
    paths: Iterable[str | Path],
    token_budget_manager: TokenBudgetManager | None = None,
) -> str:
    blocks: list[dict[str, str]] = []

    for raw_path in paths:
        path = Path(raw_path)
        if not path.exists() or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        block_text = f"\n\n# {path}\n{text}"
        blocks.append(
            {
                "priority": _priority_for_path(path),
                "text": block_text,
            }
        )

    if token_budget_manager is None:
        return "".join(block["text"] for block in blocks)

    return token_budget_manager.truncate_blocks(blocks)


def get_recent_history_text(
    history_dir: str | Path,
    limit: int | None = None,
    token_budget_manager: TokenBudgetManager | None = None,
) -> str:
    history_path = Path(history_dir)
    if not history_path.exists():
        return ""

    files = sorted(
        (path for path in history_path.iterdir() if path.is_file()),
        key=lambda path: path.stat().st_mtime,
    )
    if limit is not None:
        files = files[-limit:]

    blocks: list[dict[str, str]] = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        if token_budget_manager is not None and "<turn" in text:
            text = token_budget_manager.truncate_turns(text)
        blocks.append(
            {
                "priority": _priority_for_path(path),
                "text": f"\n\n# {path.name}\n{text}",
            }
        )

    if token_budget_manager is None:
        return "".join(block["text"] for block in blocks)

    return token_budget_manager.truncate_blocks(blocks)


def _priority_for_path(path: Path) -> str:
    normalized = str(path).lower()
    if any(hint in normalized for hint in CONSENSUS_PRIORITY_HINTS):
        return "HIGH"
    return "LOW"
<<<FILE_CONTENT_END>>>
<verification_command>python3 -m py_compile workbench/context_implementation.py</verification_command>
