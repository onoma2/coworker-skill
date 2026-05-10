import sys
import unittest
from pathlib import Path

# Ensure the main scripts directory is on the path
sys.path.insert(0, str(Path(__file__).parent.parent / "skills" / "coworker-main" / "scripts"))

from coworker_lib import SwarmOrchestrator


class TestSwarmOrchestratorInit(unittest.TestCase):
    def test_script_map_initialization(self):
        orch = SwarmOrchestrator()
        self.assertIsInstance(orch.script_map, dict)
        self.assertIn("ask", orch.script_map)
", orch.script_map)
        self.assertIn("brainstorm", orch.script_map)
        self.assertIn("vote", orch.script_map)
        self.assertIn("iterate", orch.script_map)
        self.assertIn("meeting", orch.script_map)
        self.assertIn("vision-check", orch.script_map)
        self.assertIn("grillme", orch.script_map)
        for key, val in orch.script_map.items():
            self.assertIsInstance(val, str)
            self.assertTrue(val.endswith(".py"))


if __name__ == "__main__":
    unittest.main()
