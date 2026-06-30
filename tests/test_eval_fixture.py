from __future__ import annotations

from pathlib import Path

import yaml


def test_eval_fixture_ships_with_five_questions() -> None:
    fixture = yaml.safe_load(Path("tests/fixtures/questions.yaml").read_text(encoding="utf-8"))
    questions = fixture["questions"]

    assert len(questions) >= 5
    assert all(item["query"] for item in questions)
