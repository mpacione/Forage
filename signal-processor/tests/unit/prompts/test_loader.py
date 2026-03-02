from __future__ import annotations

import pytest


class TestLoadPrompt:
    def test_loads_prompt_from_file(self, tmp_path: object) -> None:
        from pathlib import Path

        from src.prompts.loader import load_prompt

        prompts_dir = Path(str(tmp_path)) / "prompts"
        prompts_dir.mkdir()
        template_file = prompts_dir / "test_prompt.txt"
        template_file.write_text("Hello, this is a prompt.")

        result = load_prompt("test_prompt.txt", prompts_dir=prompts_dir)

        assert result == "Hello, this is a prompt."

    def test_substitutes_variables(self, tmp_path: object) -> None:
        from pathlib import Path

        from src.prompts.loader import load_prompt

        prompts_dir = Path(str(tmp_path)) / "prompts"
        prompts_dir.mkdir()
        template_file = prompts_dir / "greeting.txt"
        template_file.write_text("Hello, {name}! You have {count} messages.")

        result = load_prompt(
            "greeting.txt",
            prompts_dir=prompts_dir,
            name="Alice",
            count="5",
        )

        assert result == "Hello, Alice! You have 5 messages."

    def test_loads_from_subdirectory(self, tmp_path: object) -> None:
        from pathlib import Path

        from src.prompts.loader import load_prompt

        prompts_dir = Path(str(tmp_path)) / "prompts"
        sub_dir = prompts_dir / "structuring"
        sub_dir.mkdir(parents=True)
        template_file = sub_dir / "system.txt"
        template_file.write_text("System prompt content.")

        result = load_prompt("structuring/system.txt", prompts_dir=prompts_dir)

        assert result == "System prompt content."

    def test_raises_file_not_found_for_missing_template(
        self, tmp_path: object
    ) -> None:
        from pathlib import Path

        from src.prompts.loader import load_prompt

        prompts_dir = Path(str(tmp_path)) / "prompts"
        prompts_dir.mkdir()

        with pytest.raises(FileNotFoundError, match="nonexistent.txt"):
            load_prompt("nonexistent.txt", prompts_dir=prompts_dir)

    def test_raises_key_error_for_missing_variable(
        self, tmp_path: object
    ) -> None:
        from pathlib import Path

        from src.prompts.loader import load_prompt

        prompts_dir = Path(str(tmp_path)) / "prompts"
        prompts_dir.mkdir()
        template_file = prompts_dir / "template.txt"
        template_file.write_text("Hello {name}, your role is {role}.")

        with pytest.raises(KeyError):
            load_prompt("template.txt", prompts_dir=prompts_dir, name="Bob")

    def test_uses_default_prompts_dir_when_not_specified(self) -> None:
        from src.prompts.loader import DEFAULT_PROMPTS_DIR

        assert DEFAULT_PROMPTS_DIR.name == "prompts"
        assert DEFAULT_PROMPTS_DIR.parent.name == "signal-processor"

    def test_preserves_newlines_in_template(self, tmp_path: object) -> None:
        from pathlib import Path

        from src.prompts.loader import load_prompt

        prompts_dir = Path(str(tmp_path)) / "prompts"
        prompts_dir.mkdir()
        template_file = prompts_dir / "multi.txt"
        template_file.write_text("Line one.\n\nLine three.\nLine four.")

        result = load_prompt("multi.txt", prompts_dir=prompts_dir)

        assert result == "Line one.\n\nLine three.\nLine four."

    def test_leaves_literal_braces_when_escaped(self, tmp_path: object) -> None:
        from pathlib import Path

        from src.prompts.loader import load_prompt

        prompts_dir = Path(str(tmp_path)) / "prompts"
        prompts_dir.mkdir()
        template_file = prompts_dir / "json_schema.txt"
        template_file.write_text('Output JSON: {{"title": "{title}"}}')

        result = load_prompt(
            "json_schema.txt", prompts_dir=prompts_dir, title="Test"
        )

        assert result == 'Output JSON: {"title": "Test"}'

    def test_unescapes_double_braces_without_variables(
        self, tmp_path: object
    ) -> None:
        from pathlib import Path

        from src.prompts.loader import load_prompt

        prompts_dir = Path(str(tmp_path)) / "prompts"
        prompts_dir.mkdir()
        template_file = prompts_dir / "schema.txt"
        template_file.write_text('Output: {{"key": "value"}}')

        result = load_prompt("schema.txt", prompts_dir=prompts_dir)

        assert result == 'Output: {"key": "value"}'
