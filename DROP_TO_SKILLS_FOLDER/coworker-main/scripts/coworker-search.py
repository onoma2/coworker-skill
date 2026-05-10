#!/usr/bin/env python3
"""CLI wrapper for the new CoworkSearch FTS5 functionality."""

import argparse
import os
import pathlib
import sys

# Bootstrap library path
lib_dir = pathlib.Path(__file__).resolve().parent
if str(lib_dir) not in sys.path:
    sys.path.insert(0, str(lib_dir))
from coworker_lib import CoworkSearch, get_active_session_id, mark_search_performed

def main():
    parser = argparse.ArgumentParser(description="Search the .cowork vault using FTS5")
    parser.add_argument("query", help="Keyword, #tag, or [[wikilink]] to search for")
    parser.add_argument("--limit", type=int, default=10, help="Max results to return")
    args = parser.parse_args()

    search = CoworkSearch()
    results = search.search(args.query, limit=args.limit)

    # Record proof if in a session
    session_id = get_active_session_id()
    if session_id:
        result_ids = [res['id'] for res in results]
        mark_search_performed(session_id, args.query, result_ids)

    if not results:
...
        print(f"No results found for '{args.query}'.")
        return

    print(f"=== Search Results for '{args.query}' ===")
    for res in results:
        print(f"- [{res['id']}]")
        # Print a small snippet of the content
        snippet = res['content'].strip().split('\n')[0][:80]
        print(f"  {snippet}...")
    print()

if __name__ == "__main__":
    main()
