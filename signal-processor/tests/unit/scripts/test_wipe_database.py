from __future__ import annotations

from scripts.wipe_database import confirm_wipe


class TestConfirmWipe:
    def test_returns_true_for_exact_confirmation_phrase(self) -> None:
        result = confirm_wipe(user_input="yes, delete everything")

        assert result is True

    def test_returns_false_for_yes_only(self) -> None:
        result = confirm_wipe(user_input="yes")

        assert result is False

    def test_returns_false_for_empty_input(self) -> None:
        result = confirm_wipe(user_input="")

        assert result is False

    def test_returns_false_for_no(self) -> None:
        result = confirm_wipe(user_input="no")

        assert result is False

    def test_returns_false_for_partial_match(self) -> None:
        result = confirm_wipe(user_input="yes, delete")

        assert result is False

    def test_is_case_insensitive(self) -> None:
        result = confirm_wipe(user_input="Yes, Delete Everything")

        assert result is True

    def test_strips_whitespace(self) -> None:
        result = confirm_wipe(user_input="  yes, delete everything  ")

        assert result is True
