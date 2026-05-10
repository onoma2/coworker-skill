import pathlib
import sys
import pytest

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_token_budget_manager_detects_overflow():
    # Heuristic: 1 token approx 4 characters
    # 1000 tokens limit = 4000 characters
    manager = coworker_lib.TokenBudgetManager(token_limit=100)
    
    # Tiny string should pass
    assert manager.is_within_budget("hello world") is True
    
    # Large string should fail (400+ chars)
    large_string = "a" * 500
    assert manager.is_within_budget(large_string) is False

def test_token_budget_manager_truncates_by_priority():
    # Limit: 20 tokens (approx 80 chars)
    manager = coworker_lib.TokenBudgetManager(token_limit=20)
    
    # High priority: Consensus (should be preserved)
    # Low priority: Extra context (should be truncated first)
    high_prio = "HIGH: Consensus decision about architecture." # ~40 chars
    low_prio = "LOW: Some extra data that is too long for the window." # ~50 chars
    
    # Total chars: 90. 
    # Truncated version should contain high_prio but cut low_prio
    result = manager.truncate_blocks([
        {"priority": "HIGH", "text": high_prio},
        {"priority": "LOW", "text": low_prio}
    ])
    
    assert high_prio in result
    assert "LOW:" in result
    assert len(result) <= 90

def test_token_budget_manager_handles_turn_boundaries():
    manager = coworker_lib.TokenBudgetManager(token_limit=10) # Very small limit
    
    # Should truncate at the <turn> boundary to keep XML valid
    text = """
<turn seq='1'>Turn 1 content.</turn>
<turn seq='2'>Turn 2 content.</turn>
<turn seq='3'>Turn 3 content.</turn>
"""
    result = manager.truncate_turns(text)
    
    assert "<turn seq='3'>" in result
    assert "<turn seq='1'>" not in result # Should drop earliest turns
    assert result.startswith("<turn")
    assert result.endswith("</turn>")
