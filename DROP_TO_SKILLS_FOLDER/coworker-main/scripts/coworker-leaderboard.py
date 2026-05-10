#!/usr/bin/env python3
"""
Coworker Fact-Based Model Ranking Tool.
CLI wrapper for LeaderboardEngine to inspect local model capabilities.
"""

import os
import pathlib
import sys

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

from coworker_lib import LeaderboardEngine, find_project_root

def main():
    root = find_project_root()
    engine = LeaderboardEngine(root)
    
    # 1. Discover local models via the engine
    local_discovery = engine.discover_local_models()
    
    # 2. Map and Rank
    ranked_results = []
    seen_canonical = set()
    
    for provider, models in local_discovery.items():
        for model_name in models:
            c_local = engine.canonicalize(model_name)
            if c_local in seen_canonical: continue
            
            score = engine.get_model_score(model_name)
            # Find the display name from the engine's internal benchmarks
            display_name = "Unknown"
            for b in engine._benchmarks:
                if b["canonical"] == c_local:
                    display_name = b["model"]
                    break
            
            ranked_results.append({
                "local_name": model_name,
                "display_name": display_name,
                "score": score
            })
            seen_canonical.add(c_local)

    # 3. Output results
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
