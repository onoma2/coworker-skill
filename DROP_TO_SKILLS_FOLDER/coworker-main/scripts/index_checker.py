import os
import sys
import json

from coworker_lib import CoworkSearch

class IndexConsistencyChecker:
    def check(self, project_root):
        sessions_dir = os.path.join(project_root, ".cowork", "sessions")
        index_path = os.path.join(sessions_dir, "Index.md")
        if not os.path.isdir(sessions_dir):
            return {"orphaned_files": [], "error": f"Sessions directory not found"}
        if not os.path.exists(index_path):
            return {"orphaned_files": [], "error": f"Index.md not found"}
        try:
            disk_files = {f for f in os.listdir(sessions_dir) if f.endswith(".md") and f != "Index.md"}
            with open(index_path, "r", encoding="utf-8") as f:
                index_content = f.read()
            wikilinks = CoworkSearch.extract_entities(index_content)
            indexed_files = {f"{os.path.basename(link.strip('[]'))}.md" for link in wikilinks if "sessions/" in link}
            orphaned_files = sorted(list(disk_files - indexed_files))
            return {"orphaned_files": orphaned_files}
        except Exception as e:
            return {"orphaned_files": [], "error": str(e)}

if __name__ == "__main__":
    # <verification_command>python3 skills/coworker-main/scripts/index_checker.py .</verification_command>
    checker = IndexConsistencyChecker()
    print(json.dumps(checker.check(sys.argv[1] if len(sys.argv) > 1 else "."), indent=2))
