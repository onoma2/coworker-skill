import pathlib
import sys
import pytest
import sqlite3

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

def test_cowork_search_indexes_and_retrieves_note(tmp_path):
    # Setup a fake project root
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    
    search = coworker_lib.CoworkSearch(project_root)
    
    # Index a note
    note_id = "test-note"
    content = "This is a #test note about [[other-note]]."
    search.index_note(note_id, content)
    
    # Search by keyword
    results = search.search("test")
    assert len(results) == 1
    assert results[0]["id"] == note_id
    
    # Search by entity (tag)
    results = search.search("#test")
    assert len(results) == 1
    
    # Search by entity (wikilink)
    results = search.search("[[other-note]]")
    assert len(results) == 1

def test_cowork_search_ranking(tmp_path):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    search = coworker_lib.CoworkSearch(project_root)
    
    search.index_note("note1", "The quick brown fox jumps over the lazy dog.")
    search.index_note("note2", "Foxes are very clever animals.")
    search.index_note("note3", "A brown dog and a brown fox.")
    
    # Search for 'brown' - note3 has it twice, note1 has it once
    results = search.search("brown")
    assert len(results) == 2
    assert results[0]["id"] == "note3"
    assert results[1]["id"] == "note1"

def test_cowork_search_wikilink_partial_match(tmp_path):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    search = coworker_lib.CoworkSearch(project_root)
    
    search.index_note("note1", "See [[auth-module]]")
    
    # Exact match for the entity should work
    assert len(search.search("[[auth-module]]")) == 1
    
    # Match for part of the wikilink should also work if tokenizer allows
    assert len(search.search("auth-module")) == 1

def test_coworker_lib_integration_indexes_on_write(tmp_path, monkeypatch):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    (project_root / ".cowork" / "config.json").write_text('{"models": {}, "roles": {}}', encoding="utf-8")
    monkeypatch.setattr(coworker_lib, "find_project_root", lambda start=None: project_root)
    
    # Test write_evergreen_note
    coworker_lib.write_evergreen_note(
        note_id="arch-pattern",
        title="Architecture Pattern",
        body="Use #clean-architecture for system isolation.",
        project_root=project_root
    )
    
    search = coworker_lib.CoworkSearch(project_root)
    results = search.search("#clean-architecture")
    assert len(results) == 1
    assert results[0]["id"] == "notes/arch-pattern"
    
    # Test log_session
    coworker_lib.log_session(
        schema="brainstorm",
        transcript="Discussing [[arch-pattern]] and #security.",
        state={"providers": ["goose"]},
        project_root=project_root
    )
    
    results = search.search("#security")
    assert len(results) == 1
    assert results[0]["id"].startswith("sessions/")

def test_cowork_search_get_relevant_context(tmp_path):
    project_root = tmp_path
    (project_root / ".cowork").mkdir()
    search = coworker_lib.CoworkSearch(project_root)
    
    # Index some decisions
    search.index_note("consensus/d101", "Decision: Use SQLite for memory.")
    search.index_note("consensus/d102", "Decision: Use FTS5 for search.")
    
    # Get context for a query related to search
    context = search.get_relevant_context("How should we implement search?")
    
    assert "GROUND TRUTH (Relevant Past Decisions):" in context
    assert "d102" in context
    assert "Use FTS5 for search" in context

def test_render_prompts_include_autonomous_context():
    payload = coworker_lib.PromptPayload(
        mode="analysis",
        primary_text="How to search?",
        autonomous_context="GROUND TRUTH: Decision d102 says use FTS5."
    )
    
    analysis_prompt = coworker_lib.render_analysis_prompt(payload)
    assert "GROUND TRUTH: Decision d102 says use FTS5." in analysis_prompt
    
    payload_gen = coworker_lib.PromptPayload(
        mode="generation",
        primary_text="Write search.py",
        target="search.py",
        autonomous_context="GROUND TRUTH: Decision d102 says use FTS5."
    )
    generation_prompt = coworker_lib.render_generation_prompt(payload_gen)
    assert "GROUND TRUTH: Decision d102 says use FTS5." in generation_prompt

def test_cowork_search_extract_entities():
    content = "Link to [[auth-module]] and tag #security. Ignore [[incomplete and #broken."
    entities = coworker_lib.CoworkSearch.extract_entities(content)
    
    assert "[[auth-module]]" in entities
    assert "#security" in entities
    assert "[[incomplete" not in entities
    assert "#broken." not in entities
