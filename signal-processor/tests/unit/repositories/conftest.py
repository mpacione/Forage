from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock


def make_mock_driver() -> MagicMock:
    driver = MagicMock()
    session = AsyncMock()
    tx = AsyncMock()

    tx.run = AsyncMock(return_value=AsyncMock())

    async def _execute_write(fn, *args, **kwargs):  # type: ignore[no-untyped-def]
        return await fn(tx, *args, **kwargs)

    session.execute_write = AsyncMock(side_effect=_execute_write)
    session.tx = tx

    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=session)
    ctx.__aexit__ = AsyncMock(return_value=False)

    driver.session.return_value = ctx

    return driver
