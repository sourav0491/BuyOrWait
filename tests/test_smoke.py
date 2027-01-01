import asyncio

import priceagents


def test_pricagents_import():
    assert priceagents is not None


async def test_async_runner_works():
    await asyncio.sleep(0.1)
    assert True
