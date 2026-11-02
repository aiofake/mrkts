import asyncio

import pytest

import mrkts.client as client_module
import mrkts.pool as pool_module
from mrkts import MrktPool

from .conftest import FakeHTTP


@pytest.mark.asyncio
async def test_pool_reuses_bounded_workers_and_preserves_result_order(monkeypatch):
    sessions = []

    def make_session(**kwargs):
        session = FakeHTTP()
        session.headers.update(kwargs["headers"])
        sessions.append(session)
        return session

    monkeypatch.setattr(client_module, "ClientSession", make_session)
    pool = MrktPool(
        tokens=["a", "b", "c", "d"],
        concurrency=2,
        preload=("user",),
    )
    worker_ids = set()

    async def callback(client):
        await client.start()
        worker_ids.add(id(client))
        await asyncio.sleep(0.001 if client.token == "a" else 0)
        return client.token

    async with pool:
        results = await pool.map(callback)

    assert results == ["a", "b", "c", "d"]
    assert len(worker_ids) == 2
    assert len(sessions) == 2
    assert all(session.closed for session in sessions)


@pytest.mark.asyncio
async def test_pool_workers_receive_custom_aliases(monkeypatch):
    def make_session(**kwargs):
        session = FakeHTTP()
        session.headers.update(kwargs["headers"])
        return session

    monkeypatch.setattr(client_module, "ClientSession", make_session)
    pool = MrktPool(
        tokens=["a"],
        preload=("market",),
        aliases={"gift_api": "market.gifts"},
    )

    async def callback(client):
        return client.gift_api is client.market.gifts

    assert await pool.map(callback) == [True]


@pytest.mark.asyncio
async def test_pool_returns_callback_exception_in_its_result_slot(monkeypatch):
    def make_session(**kwargs):
        session = FakeHTTP()
        session.headers.update(kwargs["headers"])
        return session

    monkeypatch.setattr(client_module, "ClientSession", make_session)
    pool = MrktPool(tokens=["a", "b", "c"], concurrency=2)

    async def callback(client):
        if client.token == "b":
            raise ValueError("callback failed")
        return client.token

    results = await pool.map(callback)

    assert results[0] == "a"
    assert isinstance(results[1], ValueError)
    assert str(results[1]) == "callback failed"
    assert results[2] == "c"


@pytest.mark.asyncio
async def test_pool_start_propagates_session_refresh_failure(monkeypatch):
    async def get_tokens(*args, **kwargs):
        raise RuntimeError("Failed to refresh Telegram session at index 1")

    monkeypatch.setattr(pool_module, "get_tokens", get_tokens)
    pool = MrktPool(sessions=["a", "b", "c"])

    with pytest.raises(RuntimeError, match="index 1"):
        await pool.start()

    assert pool.clients == []
