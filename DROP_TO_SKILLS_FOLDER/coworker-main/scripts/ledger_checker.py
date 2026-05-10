import os
import sys
import json
from coworker_lib import CoworkConsensus

class LedgerIntegrityChecker:
    """
    Checks the integrity of the consensus ledger by ensuring all superseded
    decision IDs actually exist.
    """

    def check(self, project_root: str) -> dict:
        """
        Verifies that every ID in the supersedes array of each decision
        exists in the ledger.

        Args:
            project_root (str): The root directory of the project containing the .cowork directory.

        Returns:
            dict: A dictionary with 'status' ('ok' or 'error') and 'missing_ids',
                  a list of IDs that are referenced but not found.
        """
        consensus_path = os.path.join(project_root, ".cowork", "consensus.jsonl")
        if not os.path.exists(consensus_path):
            return {"status": "ok", "missing_ids": []}

        try:
            consensus = CoworkConsensus(consensus_path)
            all_decision_ids = set(consensus._entries.keys())
            all_decisions = list(consensus._entries.values())
        except Exception as e:
            return {"status": "error", "message": f"Failed to load or parse ledger: {e}", "missing_ids": []}


        missing_ids = []
        for decision in all_decisions:
            referencing_id = decision.get("id")
            for superseded_id in decision.get("supersedes", []):
                if superseded_id not in all_decision_ids:
                    missing_ids.append({
                        "missing_id": superseded_id,
                        "referenced_by": referencing_id
                    })

        if missing_ids:
            # Sort for deterministic output
            sorted_missing = sorted(missing_ids, key=lambda x: (x['missing_id'], x['referenced_by']))
            return {"status": "error", "missing_ids": sorted_missing}

        return {"status": "ok", "missing_ids": []}

def main():
    """
    <verification_command>
    python3 skills/coworker-main/scripts/ledger_checker.py .
    </verification_command>
    """
    if len(sys.argv) != 2:
        print(json.dumps({"status": "error", "message": "Usage: python3 ledger_checker.py <project_root>"}, indent=2))
        sys.exit(1)

    project_root_arg = sys.argv[1]
    checker = LedgerIntegrityChecker()
    result = checker.check(project_root_arg)

    print(json.dumps(result, indent=2))

    if result["status"] == "error":
        sys.exit(1)

if __name__ == "__main__":
    main()
