"""Tests for prompt rendering and provider-native file referencing (third mode)."""

from __future__ import annotations

import importlib.util
import pathlib
import sys
from unittest.mock import MagicMock, patch

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib as lib


def _load_script_module(name: str, filename: str):
    path = SCRIPTS_DIR / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ask_codex = _load_script_module("ask_codex", "ask-codex.py")
ask_goose = _load_script_module("ask_goose", "ask-goose.py")
ask_gemini = _load_script_module("ask_gemini", "ask-gemini.py")
ask_ollama = _load_script_module("ask_ollama", "ask-ollama.py")
task_codex = _load_script_module("task_codex", "task-codex.py")
task_goose = _load_script_module("task_goose", "task-goose.py")
task_gemini = _load_script_module("task_gemini", "task-gemini.py")
task_ollama = _load_script_module("task_ollama", "task-ollama.py")


class TestPromptPayload:
    def test_context_paths_defaults_to_empty_tuple(self):
        payload = lib.PromptPayload(mode="analysis", primary_text="hello")
        assert payload.context_paths == ()

    def test_context_paths_accepts_tuple_of_paths(self):
        payload = lib.PromptPayload(
            mode="analysis",
            primary_text="hello",
            context_paths=("src/auth.ts", "tests/auth.test.ts"),
        )
        assert payload.context_paths == ("src/auth.ts", "tests/auth.test.ts")


class TestRenderAnalysisPrompt:
    def test_inline_corpus_mode(self):
        payload = lib.PromptPayload(
            mode="analysis",
            primary_text="What does this do?",
            corpus="<file path='a.py'>\nprint(1)\n</file>",
            use_attached_files=False,
        )
        prompt = lib.render_analysis_prompt(payload)
        assert "<corpus>" in prompt
        assert "print(1)" in prompt
        assert "attached files" not in prompt

    def test_generic_attached_files_mode_without_paths(self):
        payload = lib.PromptPayload(
            mode="analysis",
            primary_text="What does this do?",
            use_attached_files=True,
        )
        prompt = lib.render_analysis_prompt(payload)
        assert "Use only the attached files." in prompt
        assert "<corpus>" not in prompt

    def test_provider_reads_files_mode_lists_paths(self):
        payload = lib.PromptPayload(
            mode="analysis",
            primary_text="What does this do?",
            use_attached_files=True,
            context_paths=("src/auth.ts", "tests/auth.test.ts"),
        )
        prompt = lib.render_analysis_prompt(payload)
        assert "The following files are available in the workspace" in prompt
        assert "- src/auth.ts" in prompt
        assert "- tests/auth.test.ts" in prompt
        assert "<corpus>" not in prompt
        assert "Use only the attached files." not in prompt

    def test_provider_reads_files_mode_preserves_question(self):
        payload = lib.PromptPayload(
            mode="analysis",
            primary_text="Explain the auth flow",
            use_attached_files=True,
            context_paths=("src/auth.ts",),
        )
        prompt = lib.render_analysis_prompt(payload)
        assert "Question: Explain the auth flow" in prompt


class TestRenderGenerationPrompt:
    def test_reference_context_inline(self):
        payload = lib.PromptPayload(
            mode="generation",
            primary_text="Generate a login form",
            target="src/Login.tsx",
            context="Use TypeScript and React hooks.",
        )
        prompt = lib.render_generation_prompt(payload)
        assert "Reference context:" in prompt
        assert "Use TypeScript and React hooks." in prompt

    def test_reference_files_listed_when_context_paths_set(self):
        payload = lib.PromptPayload(
            mode="generation",
            primary_text="Generate a login form",
            target="src/Login.tsx",
            context_paths=("src/auth.ts", "src/User.ts"),
        )
        prompt = lib.render_generation_prompt(payload)
        assert "Reference files (read these for style and import patterns):" in prompt
        assert "- src/auth.ts" in prompt
        assert "- src/User.ts" in prompt

    def test_reference_files_and_inline_context_can_coexist(self):
        payload = lib.PromptPayload(
            mode="generation",
            primary_text="Generate a login form",
            target="src/Login.tsx",
            context_paths=("src/auth.ts",),
            context="Use TypeScript and React hooks.",
        )
        prompt = lib.render_generation_prompt(payload)
        assert "- src/auth.ts" in prompt
        assert "Use TypeScript and React hooks." in prompt

    def test_no_reference_files_or_context(self):
        payload = lib.PromptPayload(
            mode="generation",
            primary_text="Generate a login form",
            target="src/Login.tsx",
        )
        prompt = lib.render_generation_prompt(payload)
        assert "Reference files" not in prompt
        assert "Reference context" not in prompt
        assert "Write: Generate a login form" in prompt


class TestAskWrappersUseProviderReadsFilesMode:
    """Verify ask-* wrappers pass context_paths instead of inlining corpus."""

    @patch.object(ask_codex, "ensure_binary", return_value="codex")
    @patch.object(ask_codex, "validate_existing_paths", side_effect=lambda p, **_: p)
    @patch.object(ask_codex, "resolve_text_input", return_value="What is this?")
    @patch.object(ask_codex, "CoworkSearch", side_effect=Exception("skip search"))
    @patch.object(ask_codex, "get_coworker_guidelines_text", return_value="")
    @patch.object(ask_codex, "get_consensus_summary_text", return_value="")
    @patch.object(ask_codex, "get_recent_history_text", return_value="")
    @patch.object(ask_codex, "get_model_for_role", return_value="")
    @patch.object(ask_codex, "build_codex_env")
    @patch.object(ask_codex, "run_with_preview", return_value=(0, "ok", "", 0, 0))
    @patch.object(ask_codex, "safe_rmtree")
    def test_ask_codex_passes_paths_not_corpus(
        self, mock_rm, mock_run, mock_env, *_
    ):
        mock_env.return_value = MagicMock(base_dir=pathlib.Path("/tmp"))
        with patch.object(sys, "argv", ["ask-codex.py", "--paths", "a.py", "b.py", "--question", "What is this?"]):
            try:
                ask_codex.main()
            except SystemExit:
                pass

        call_kwargs = mock_run.call_args[1]
        prompt = call_kwargs.get("stdin_text", "")
        assert "The following files are available in the workspace" in prompt
        assert "- a.py" in prompt
        assert "- b.py" in prompt
        assert "<corpus>" not in prompt

    @patch.object(ask_goose, "ensure_binary", return_value="goose")
    @patch.object(ask_goose, "validate_existing_paths", side_effect=lambda p, **_: p)
    @patch.object(ask_goose, "resolve_text_input", return_value="What is this?")
    @patch.object(ask_goose, "CoworkSearch", side_effect=Exception("skip search"))
    @patch.object(ask_goose, "get_coworker_guidelines_text", return_value="")
    @patch.object(ask_goose, "get_consensus_summary_text", return_value="")
    @patch.object(ask_goose, "get_recent_history_text", return_value="")
    @patch.object(ask_goose, "get_model_for_role", return_value="")
    @patch.object(ask_goose, "build_goose_env", return_value=MagicMock())
    @patch.object(ask_goose, "run_with_preview", return_value=(0, "ok", "", 0, 0))
    def test_ask_goose_passes_paths_not_corpus(
        self, mock_run, *_
    ):
        with patch.object(sys, "argv", ["ask-goose.py", "--paths", "a.py", "b.py", "--question", "What is this?"]):
            try:
                ask_goose.main()
            except SystemExit:
                pass

        cmd = mock_run.call_args[0][0]
        prompt = cmd[cmd.index("-t") + 1]
        assert "The following files are available in the workspace" in prompt
        assert "- a.py" in prompt
        assert "- b.py" in prompt
        assert "<corpus>" not in prompt

    @patch.object(ask_gemini, "ensure_binary", return_value="gemini")
    @patch.object(ask_gemini, "validate_existing_paths", side_effect=lambda p, **_: p)
    @patch.object(ask_gemini, "resolve_text_input", return_value="What is this?")
    @patch.object(ask_gemini, "CoworkSearch", side_effect=Exception("skip search"))
    @patch.object(ask_gemini, "get_coworker_guidelines_text", return_value="")
    @patch.object(ask_gemini, "get_consensus_summary_text", return_value="")
    @patch.object(ask_gemini, "get_recent_history_text", return_value="")
    @patch.object(ask_gemini, "get_model_for_role", return_value="")
    @patch.object(ask_gemini, "build_gemini_env", return_value=MagicMock())
    @patch.object(ask_gemini, "run_with_preview", return_value=(0, "ok", "", 0, 0))
    def test_ask_gemini_passes_paths_not_corpus(
        self, mock_run, *_
    ):
        with patch.object(sys, "argv", ["ask-gemini.py", "--paths", "a.py", "b.py", "--question", "What is this?"]):
            try:
                ask_gemini.main()
            except SystemExit:
                pass

        cmd = mock_run.call_args[0][0]
        prompt = cmd[cmd.index("-p") + 1]
        assert "The following files are available in the workspace" in prompt
        assert "- a.py" in prompt
        assert "- b.py" in prompt
        assert "<corpus>" not in prompt

    @patch.object(ask_ollama, "ensure_binary", return_value="ollama")
    @patch.object(ask_ollama, "validate_existing_paths", side_effect=lambda p, **_: p)
    @patch.object(ask_ollama, "resolve_text_input", return_value="What is this?")
    @patch.object(ask_ollama, "CoworkSearch", side_effect=Exception("skip search"))
    @patch.object(ask_ollama, "get_coworker_guidelines_text", return_value="")
    @patch.object(ask_ollama, "get_consensus_summary_text", return_value="")
    @patch.object(ask_ollama, "get_recent_history_text", return_value="")
    @patch.object(ask_ollama, "get_model_for_role", return_value="")
    @patch.object(ask_ollama, "build_ollama_env", return_value=MagicMock())
    def test_ask_ollama_passes_paths_not_corpus(
        self, *_
    ):
        mock_proc = MagicMock()
        mock_proc.communicate.return_value = ("ok", "")
        mock_proc.returncode = 0
        with patch("subprocess.Popen", return_value=mock_proc):
            with patch.object(sys, "argv", ["ask-ollama.py", "--paths", "a.py", "b.py", "--question", "What is this?"]):
                try:
                    ask_ollama.main()
                except SystemExit:
                    pass

        call_kwargs = mock_proc.communicate.call_args[1]
        prompt = call_kwargs.get("input", "")
        assert "The following files are available in the workspace" in prompt
        assert "- a.py" in prompt
        assert "- b.py" in prompt
        assert "<corpus>" not in prompt


class TestTaskWrappersUseProviderReadsFilesMode:
    """Verify task-* wrappers pass context_paths instead of inlining corpus."""

    @patch.object(task_codex, "ensure_binary", return_value="codex")
    @patch.object(task_codex, "validate_existing_paths", side_effect=lambda p, **_: p)
    @patch.object(task_codex, "resolve_text_input", return_value="Generate auth")
    @patch.object(task_codex, "CoworkSearch", side_effect=Exception("skip search"))
    @patch.object(task_codex, "get_coworker_guidelines_text", return_value="")
    @patch.object(task_codex, "get_consensus_summary_text", return_value="")
    @patch.object(task_codex, "get_recent_history_text", return_value="")
    @patch.object(task_codex, "get_model_for_role", return_value="")
    @patch.object(task_codex, "build_codex_env")
    @patch.object(task_codex, "run_with_preview", return_value=(0, "ok", "", 0, 0))
    @patch.object(task_codex, "safe_rmtree")
    @patch.object(task_codex, "XMLSchemaValidator")
    @patch.object(task_codex, "strip_fences", return_value="ok")
    def test_task_codex_passes_paths_not_corpus(
        self, mock_strip, mock_validator, mock_rm, mock_run, mock_env, *_
    ):
        mock_env.return_value = MagicMock(base_dir=pathlib.Path("/tmp"))
        mock_validator.return_value.validate.return_value = True
        with patch.object(sys, "argv", ["task-codex.py", "--paths", "a.py", "b.py", "--target", "out.py", "--spec", "Generate auth"]):
            try:
                task_codex.main()
            except SystemExit:
                pass

        call_kwargs = mock_run.call_args[1]
        prompt = call_kwargs.get("stdin_text", "")
        assert "Reference files (read these for style and import patterns):" in prompt
        assert "- a.py" in prompt
        assert "- b.py" in prompt
        assert "<corpus>" not in prompt

    @patch.object(task_goose, "ensure_binary", return_value="goose")
    @patch.object(task_goose, "validate_existing_paths", side_effect=lambda p, **_: p)
    @patch.object(task_goose, "resolve_text_input", return_value="Generate auth")
    @patch.object(task_goose, "CoworkSearch", side_effect=Exception("skip search"))
    @patch.object(task_goose, "get_coworker_guidelines_text", return_value="")
    @patch.object(task_goose, "get_consensus_summary_text", return_value="")
    @patch.object(task_goose, "get_recent_history_text", return_value="")
    @patch.object(task_goose, "get_model_for_role", return_value="")
    @patch.object(task_goose, "build_goose_env", return_value=MagicMock())
    @patch.object(task_goose, "run_with_preview", return_value=(0, "ok", "", 0, 0))
    @patch.object(task_goose, "XMLSchemaValidator")
    @patch.object(task_goose, "extract_sentinel_block", return_value="ok")
    def test_task_goose_passes_paths_not_corpus(
        self, mock_extract, mock_validator, mock_run, *_
    ):
        mock_validator.return_value.validate.return_value = True
        with patch.object(sys, "argv", ["task-goose.py", "--paths", "a.py", "b.py", "--target", "out.py", "--spec", "Generate auth"]):
            try:
                task_goose.main()
            except SystemExit:
                pass

        cmd = mock_run.call_args[0][0]
        prompt = cmd[cmd.index("-t") + 1]
        assert "Reference files (read these for style and import patterns):" in prompt
        assert "- a.py" in prompt
        assert "- b.py" in prompt
        assert "<corpus>" not in prompt

    @patch.object(task_gemini, "ensure_binary", return_value="gemini")
    @patch.object(task_gemini, "validate_existing_paths", side_effect=lambda p, **_: p)
    @patch.object(task_gemini, "resolve_text_input", return_value="Generate auth")
    @patch.object(task_gemini, "CoworkSearch", side_effect=Exception("skip search"))
    @patch.object(task_gemini, "get_coworker_guidelines_text", return_value="")
    @patch.object(task_gemini, "get_consensus_summary_text", return_value="")
    @patch.object(task_gemini, "get_recent_history_text", return_value="")
    @patch.object(task_gemini, "get_model_for_role", return_value="")
    @patch.object(task_gemini, "build_gemini_env", return_value=MagicMock())
    @patch.object(task_gemini, "run_with_preview", return_value=(0, "ok", "", 0, 0))
    @patch.object(task_gemini, "XMLSchemaValidator")
    @patch.object(task_gemini, "extract_sentinel_block", return_value="ok")
    def test_task_gemini_passes_paths_not_corpus(
        self, mock_extract, mock_validator, mock_run, *_
    ):
        mock_validator.return_value.validate.return_value = True
        with patch.object(sys, "argv", ["task-gemini.py", "--paths", "a.py", "b.py", "--target", "out.py", "--spec", "Generate auth"]):
            try:
                task_gemini.main()
            except SystemExit:
                pass

        cmd = mock_run.call_args[0][0]
        prompt = cmd[cmd.index("-p") + 1]
        assert "Reference files (read these for style and import patterns):" in prompt
        assert "- a.py" in prompt
        assert "- b.py" in prompt
        assert "<corpus>" not in prompt

    @patch.object(task_ollama, "ensure_binary", return_value="ollama")
    @patch.object(task_ollama, "validate_existing_paths", side_effect=lambda p, **_: p)
    @patch.object(task_ollama, "resolve_text_input", return_value="Generate auth")
    @patch.object(task_ollama, "CoworkSearch", side_effect=Exception("skip search"))
    @patch.object(task_ollama, "get_coworker_guidelines_text", return_value="")
    @patch.object(task_ollama, "get_consensus_summary_text", return_value="")
    @patch.object(task_ollama, "get_recent_history_text", return_value="")
    @patch.object(task_ollama, "get_model_for_role", return_value="")
    @patch.object(task_ollama, "build_ollama_env", return_value=MagicMock())
    @patch.object(task_ollama, "XMLSchemaValidator")
    @patch.object(task_ollama, "extract_sentinel_block", return_value="ok")
    def test_task_ollama_passes_paths_not_corpus(
        self, mock_extract, mock_validator, *_
    ):
        mock_validator.return_value.validate.return_value = True
        mock_proc = MagicMock()
        mock_proc.stdout = MagicMock()
        mock_proc.stdout.readline.return_value = b"ok"
        mock_proc.poll.return_value = 0
        mock_proc.returncode = 0
        with patch("subprocess.Popen", return_value=mock_proc):
            with patch.object(sys, "argv", ["task-ollama.py", "--paths", "a.py", "b.py", "--target", "out.py", "--spec", "Generate auth"]):
                try:
                    task_ollama.main()
                except SystemExit:
                    pass

        written = mock_proc.stdin.write.call_args[0][0]
        prompt = written.decode() if isinstance(written, bytes) else written
        assert "Reference files (read these for style and import patterns):" in prompt
        assert "- a.py" in prompt
        assert "- b.py" in prompt
        assert "<corpus>" not in prompt
