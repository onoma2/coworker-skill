#!/usr/bin/env python3
"""
Helper script for Coworker Model Configuration.
Queries available models from providers and outputs a structured summary.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))

import coworker_lib

def get_ollama_models():
    if not shutil.which("ollama"):
        return []
    try:
        res = subprocess.run(["ollama", "list"], capture_output=True, text=True, check=True)
        lines = res.stdout.strip().splitlines()
        if len(lines) <= 1: return []
        # Filter for :cloud models (preferred for high-rigor)
        return [line.split()[0] for line in lines[1:] if ":cloud" in line]
    except Exception:
        return []

def get_opencode_models():
    if not shutil.which("opencode"):
        return []
    try:
        res = subprocess.run(["opencode", "models"], capture_output=True, text=True, check=True)
        # Filter for opencode-go/ models
        return [line.strip() for line in res.stdout.strip().splitlines() if line.strip().startswith("opencode-go/")]
    except Exception:
        return []

def main():
    root = coworker_lib.find_project_root()
    config = coworker_lib.load_config(root)
    
    # Known relevant models for cloud providers (since they can't be queried easily)
    known_models = {
        "gemini": ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
        "codex": ["o3", "o1", "o1-mini", "gpt-4o", "gpt-4-turbo", "gpt-4"],
        "goose": ["default"]
    }
    
    discovery = {
        "current_config": config,
        "available": {
            "gemini": known_models["gemini"],
            "codex": known_models["codex"],
            "goose": known_models["goose"],
            "ollama": get_ollama_models(),
            "opencode": get_opencode_models()
        }
    }
    
    print(json.dumps(discovery, indent=2))

if __name__ == "__main__":
    main()
