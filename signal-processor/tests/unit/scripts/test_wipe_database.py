from __future__ import annotations

from scripts.wipe_database import confirm_wipe


class TestConfirmWipe:
    def test_returns_true_for_exact_confirmation_phrase(self) -> None:
        counts = {"signals": 5, "entities": 10, "relationships": 3, "dead_letters": 2}

        result = confirm_wipe(counts, user_input="yes, delete everything")

        assert result is True

    def test_returns_false_for_yes_only(self) -> None:
        counts = {"signals": 5, "entities": 10, "relationships": 3, "dead_letters": 2}

        result = confirm_wipe(counts, user_input="yes")

        assert result is False

    def test_returns_false_for_empty_input(self) -> None:
        counts = {"signals": 0, "entities": 0, "relationships": 0, "dead_letters": 0}

        result = confirm_wipe(counts, user_input="")

        assert result is False

    def test_returns_false_for_no(self) -> None:
        counts = {"signals": 100, "entities": 50, "relationships": 25, "dead_letters": 0}

        result = confirm_wipe(counts, user_input="no")

        assert result is False

    def test_returns_false_for_partial_match(self) -> None:
        counts = {"signals": 1, "entities": 1, "relationships": 0, "dead_letters": 0}

        result = confirm_wipe(counts, user_input="yes, delete")

        assert result is False

    def test_is_case_insensitive(self) -> None:
        counts = {"signals": 5, "entities": 10, "relationships": 3, "dead_letters": 2}

        result = confirm_wipe(counts, user_input="Yes, Delete Everything")

        assert result is True

    def test_strips_whitespace(self) -> None:
        counts = {"signals": 5, "entities": 10, "relationships": 3, "dead_letters": 2}

        result = confirm_wipe(counts, user_input="  yes, delete everything  ")

        assert result is True
