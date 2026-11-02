from contextlib import aclosing
from types import SimpleNamespace

import pytest

from mrkts import MrktClient
from mrkts.workflows import fetch_feed, fetch_orders


@pytest.mark.asyncio
async def test_client_exec_invokes_async_workflow():
    client = MrktClient(token="token")

    async def workflow(received_client, value):
        assert received_client is client
        return value + 1

    assert await client.exec(workflow, 4) == 5


@pytest.mark.asyncio
async def test_fetch_feed_yields_responses_and_forwards_filters(monkeypatch):
    client = MrktClient(token="token", preload=("market",))
    client.http = SimpleNamespace(closed=False)
    requested = []

    async def feed(**filters):
        requested.append(filters)
        return {"number": len(requested)}

    monkeypatch.setattr(client.market.gifts, "feed", feed)
    stream = client.exec(
        fetch_feed,
        interval=0.001,
        count=5,
        collectionNames=["A"],
    )

    async with aclosing(stream):
        assert await anext(stream) == {"number": 1}
        assert await anext(stream) == {"number": 2}

    assert stream.ag_frame is None
    assert requested == [
        {"count": 5, "collectionNames": ["A"]},
        {"count": 5, "collectionNames": ["A"]},
    ]


@pytest.mark.asyncio
async def test_fetch_orders_yields_responses_and_forwards_filters(monkeypatch):
    client = MrktClient(token="token", preload=("market",))
    client.http = SimpleNamespace(closed=False)
    requested = []

    async def list_orders(**filters):
        requested.append(filters)
        return [{"id": str(len(requested))}]

    monkeypatch.setattr(client.market.orders, "list", list_orders)
    stream = client.exec(
        fetch_orders,
        interval=0.001,
        collectionNames=["Plush Pepe"],
    )

    async with aclosing(stream):
        assert await anext(stream) == [{"id": "1"}]
        assert await anext(stream) == [{"id": "2"}]

    assert stream.ag_frame is None
    assert requested == [
        {"collectionNames": ["Plush Pepe"]},
        {"collectionNames": ["Plush Pepe"]},
    ]


@pytest.mark.parametrize(
    "workflow",
    [fetch_feed, fetch_orders],
)
@pytest.mark.parametrize("interval", [0, -1, float("nan"), float("inf")])
def test_polling_workflows_reject_invalid_interval(workflow, interval):
    client = MrktClient(token="token", preload=("market",))
    client.http = SimpleNamespace(closed=False)

    with pytest.raises(ValueError, match="finite number greater than zero"):
        client.exec(workflow, interval=interval)


def test_fetch_feed_requires_started_client_and_market_preload():
    client = MrktClient(token="token", preload=())

    with pytest.raises(RuntimeError, match="Preload 'market'"):
        client.exec(fetch_feed)

    client = MrktClient(token="token", preload=("market",))
    with pytest.raises(RuntimeError, match="Start the MrktClient"):
        client.exec(fetch_feed)
