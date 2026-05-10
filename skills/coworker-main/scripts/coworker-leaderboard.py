#!/usr/bin/env python3
"""
Coworker Fact-Based Model Ranking Tool.
Discovers available models on the system and ranks them based on LMArena (LMSYS) Elo ratings.
"""

import csv
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import urllib.request
from typing import Dict, List, Any

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

import coworker_lib

LMARENA_URL = "https://raw.githubusercontent.com/fboulnois/llm-leaderboard-csv/main/csv/lmarena_text.csv"

def get_ollama_models() -> List[str]:
    if not shutil.which("ollama"): return []
    try:
        res = subprocess.run(["ollama", "list"], capture_output=True, text=True, check=True)
        lines = res.stdout.strip().splitlines()
        return [line.split()[0] for line in lines[1:]]
    except Exception: return []

def get_opencode_models() -> List[str]:
    if not shutil.which("opencode"): return []
    try:
        res = subprocess.run(["opencode", "models"], capture_output=True, text=True, check=True)
        return [line.strip() for line in res.stdout.strip().splitlines() if "/" in line]
    except Exception: return []

def canonicalize(name: str) -> str:
    """Normalize model name for matching."""
    name = name.lower()
    # Remove common provider prefixes
    name = re.sub(r"^(opencode-go/|byteplus-plan/|ollama/|opencode/)", "", name)
    # Remove cloud suffix
    name = name.replace(":cloud", "").replace("-latest", "")
    # Remove dates (e.g. -20250101)
    name = re.sub(r"-\d{8}", "", name)
    # Remove special chars
    name = re.sub(r"[^a-z0-9]", "", name)
    return name

def fetch_benchmarks() -> List[Dict[str, Any]]:
    """Download and parse LMArena leaderboard."""
    try:
        with urllib.request.urlopen(LMARENA_URL) as response:
            content = response.read().decode("utf-8")
        reader = csv.DictReader(content.splitlines())
        return [{
            "model": row["model"],
            "score": int(row["arena_score"]),
            "canonical": canonicalize(row["model"])
        } for row in reader]
    except Exception as e:
        print(f"[ERROR] Failed to fetch benchmarks: {e}", file=sys.stderr)
        return []

def main():
    # 1. Discover local models
    known_clouds = {
        "gemini": ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
        "codex": ["o3", "o1", "o1-mini", "gpt-4o", "gpt-4-turbo", "gpt-4"]
    }
    
    local_models = []
    local_models.extend(known_clouds["gemini"])
    local_models.extend(known_clouds["codex"])
    local_models.extend(get_ollama_models())
    local_models.extend(get_opencode_models())
    
    # 2. Fetch public benchmarks
    benchmarks = fetch_benchmarks()
    if not benchmarks:
        return

    # 3. Map local models to benchmarks
    ranked_results = []
    seen_canonical = set()
    
    for local_name in local_models:
        c_local = canonicalize(local_name)
        if c_local in seen_canonical: continue
        
        # Find best match in benchmarks
        match = None
        for b in benchmarks:
            if b["canonical"] == c_local:
                match = b
                break
        
        if match:
            ranked_results.append({
                "local_name": local_name,
                "display_name": match["model"],
                "score": match["score"]
            })
            seen_canonical.add(c_local)

    # 4. Output results
    ranked_results.sort(key=lambda x: x["score"], reverse=True)
    
    print("\n\x1b[32m=== COWORKER FACT-BASED RANKING ===\x1b[0m")
    print(f"Ranking models available via your providers:\n")
    print(f"{'Elo':<6} | {'Provider Model':<40} | {'Official Name'}")
    print("-" * 80)
    for r in ranked_results:
        color = "\x1b[33m" if r["score"] > 1300 else ""
        reset = "\x1b[0m"
        print(f"{color}{r['score']:<6}{reset} | {r['local_name']:<40} | {r['display_name']}")
    
    if not ranked_results:
        print("No matches found between local models and LMArena leaderboard.")

if __name__ == "__main__":
    main()
