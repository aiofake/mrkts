import pytest

import mrkts.client as client_module
from mrkts import MrktClient

from .conftest import FakeHTTP, FakeResponse


def test_all_modules_are_preloaded_by_default():
    client = MrktClient(token="token")

    assert hasattr(client, "market")
    assert hasattr(client, "steam")
    assert hasattr(client, "user")


def test_unknown_preload_raises_value_error():
    with pytest.raises(ValueError, match="Unknown preload"):
        MrktClient(token="token", preload=("unknown",))


def test_market_components_are_available_as_root_aliases():
    client = MrktClient(token="token", preload=("market",))

    assert client.gifts is client.market.gifts
    assert client.orders is client.market.orders
    assert client.offers is client.market.offers


def test_aliasing_can_be_disabled():
    client = MrktClient(token="token", preload=("market",), aliasing=False)

    assert not hasattr(client, "gifts")
    assert not hasattr(client, "orders")
    assert not hasattr(client, "offers")


def test_custom_aliases_can_target_preloaded_api_objects():
    client = MrktClient(
        token="token",
        preload=("market", "steam"),
        aliases={
            "my_gifts": "market.gifts",
            "cs2_skins": "steam.cs2.skins",
            "gifts": "steam.cs2.skins",
        },
    )

    assert client.my_gifts is client.market.gifts
    assert client.cs2_skins is client.steam.cs2.skins
    assert client.gifts is client.steam.cs2.skins


def test_custom_aliases_work_when_default_aliasing_is_disabled():
    client = MrktClient(
        token="token",
        preload=("market",),
        aliasing=False,
        aliases={"gift_api": "market.gifts"},
    )

    assert client.gift_api is client.market.gifts
    assert not hasattr(client, "gifts")


def test_custom_alias_requires_an_available_path():
    with pytest.raises(ValueError, match="check preload and the path"):
        MrktClient(
            token="token",
            preload=("user",),
            aliases={"gifts": "market.gifts"},
        )


def test_custom_alias_cannot_overwrite_client_attributes():
    with pytest.raises(ValueError, match="conflicts with an existing attribute"):
        MrktClient(token="token", aliases={"http": "user"})


def test_custom_alias_name_must_be_a_valid_attribute_name():
    with pytest.raises(ValueError, match="Invalid client alias name"):
        MrktClient(
            token="token",
            preload=("market",),
            aliases={"not-valid": "market.gifts"},
        )


@pytest.mark.asyncio
async def test_auth_awaits_json_and_returns_token(monkeypatch):
    client = MrktClient()
    http = FakeHTTP([FakeResponse({"token": "fresh-token"})])
    monkeypatch.setattr(client, "_setup_http", lambda: setattr(client, "http", http))

    token = await client.auth("telegram-init-data")

    assert token == "fresh-token"
    assert http.requests == [
        ("POST", "auth", {"json": {"data": "telegram-init-data"}})
    ]


@pytest.mark.asyncio
async def test_auth_rejects_response_without_token(monkeypatch):
    client = MrktClient()
    http = FakeHTTP([FakeResponse({"error": "invalid"})])
    monkeypatch.setattr(client, "_setup_http", lambda: setattr(client, "http", http))

    with pytest.raises(ValueError, match="did not contain a token"):
        await client.auth("telegram-init-data")


@pytest.mark.asyncio
async def test_init_data_constructs_client_without_unsupported_arguments(monkeypatch):
    async def get_token(init_data, *, proxy=None):
        assert init_data == "telegram-init-data"
        assert proxy is None
        return "fresh-token"

    monkeypatch.setattr(client_module, "get_token", get_token)

    client = await MrktClient.init_data("telegram-init-data", preload=("user",))

    assert client.token == "fresh-token"
    assert hasattr(client, "user")


@pytest.mark.asyncio
async def test_start_recreates_session_after_close(monkeypatch):
    sessions = []

    def make_session(**kwargs):
        session = FakeHTTP()
        sessions.append(session)
        return session

    monkeypatch.setattr(client_module, "ClientSession", make_session)
    client = MrktClient(token="token")

    await client.start()
    await client.close()
    await client.start()

    assert len(sessions) == 2
    assert sessions[0].closed
    assert not sessions[1].closed

    await client.close()
