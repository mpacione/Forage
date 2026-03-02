from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock


def make_mock_driver() -> MagicMock:
    driver = MagicMock()
    session = AsyncMock()

    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=session)
    ctx.__aexit__ = AsyncMock(return_value=False)

    driver.session.return_value = ctx

    return driver
