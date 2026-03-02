from __future__ import annotations

from pathlib import Path

DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parent.parent.parent / "prompts"


def load_prompt(
    template_name: str,
    *,
    prompts_dir: Path = DEFAULT_PROMPTS_DIR,
    **variables: str,
) -> str:
    template_path = prompts_dir / template_name

    if not template_path.exists():
        raise FileNotFoundError(
            f"Prompt template not found: {template_name} "
            f"(looked in {prompts_dir})"
        )

    template = template_path.read_text()

    return template.format(**variables)
