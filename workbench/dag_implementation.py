import json
import os
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class CoworkConsensus:
    """Formal DAG model for consensus decisions with supersession chains."""

    ledger_path: Path
    _entries: List[dict] = field(default_factory=list, repr=False)
        {
                    "id": row[0],
                    "content": row[1],
                    "timestamp": row[2],
                    "confidence": row[3],
                    "status": row[4],
                    "chain": row[5],
                }
            )

        # Prioritize terminal decisions
        def is_terminal(r: dict) -> bool:
            return r.get("status") == "committed" and "->" not in (r.get("chain") or "")

        results.sort(key=lambda r: (not is_terminal(r), r.get("timestamp", "")), reverse=True)
        return results[:limit]
