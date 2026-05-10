import pathlib
import sys
import pytest

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_xml_validator_detects_valid_schema():
    validator = coworker_lib.XMLSchemaValidator(required_tags=["verification_command"])
    
    valid_text = """
Some generated code here.
<verification_command>pytest tests/test_code.py</verification_command>
"""
    assert validator.validate(valid_text) is True

def test_xml_validator_rejects_missing_tags():
    validator = coworker_lib.XMLSchemaValidator(required_tags=["verification_command"])
    
    invalid_text = "Some code without tags."
    assert validator.validate(invalid_text) is False
    assert "missing-tag: verification_command" in validator.get_errors()

def test_xml_validator_handles_whitespace_and_formatting():
    validator = coworker_lib.XMLSchemaValidator(required_tags=["verification_command"])
    
    # Whitespace and linebreaks inside tags should be fine if we are flexible
    text = """
<verification_command>
  pytest tests/test_code.py
</verification_command>
"""
    assert validator.validate(text) is True

def test_render_generation_prompt_injects_skeleton():
    payload = coworker_lib.PromptPayload(
        mode="generation",
        primary_text="Write a hello world script",
        target="hello.py"
    )
    
    prompt = coworker_lib.render_generation_prompt(payload)
    
    # Should include a mandatory XML skeleton/instruction
    assert "<verification_command>" in prompt
    assert "MANDATORY XML SCHEMA" in prompt.upper()
