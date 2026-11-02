import asyncio
from types import SimpleNamespace

import pytest

import mrkts.utils as utils


@pytest.mark.asyncio
async def test_get_init_data_extracts_and_decodes_query_parameter(monkeypatch):
    class TelegramClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def resolve_peer(self, username):
            assert username == "mrkt"
            return SimpleNamespace(user_id=42)

        async def get_main_web_app(self, user_id, peer_id):
            return (
                "https://t.me/mrkt/app?"
                "tgWebAppData=user%3D42%26hash%3Dabc&tgWebAppVersion=8.0"
            )

    monkeypatch.setattr(utils.pyrogram, "Client", TelegramClient)

    assert await utils.get_init_data("session") == "user=42&hash=abc"


@pytest.mark.asyncio
async def test_get_init_data_rejects_url_without_init_data(monkeypatch):
    class TelegramClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def resolve_peer(self, username):
            return SimpleNamespace(user_id=42)

        async def get_main_web_app(self, user_id, peer_id):
            return "https://t.me/mrkt/app?tgWebAppVersion=8.0"

    monkeypatch.setattr(utils.pyrogram, "Client", TelegramClient)

    with pytest.raises(ValueError, match="does not contain tgWebAppData"):
        await utils.get_init_data("session")


@pytest.mark.asyncio
async def test_get_tokens_fails_explicitly_instead_of_shifting_accounts(monkeypatch):
    completed = []

    async def refresh_token(session, **kwargs):
        await asyncio.sleep(0)
        completed.append(session)
        if session == "account-b":
            raise ValueError("invalid session")
        return f"token-{session}"

    monkeypatch.setattr(utils, "refresh_token", refresh_token)

    with pytest.raises(RuntimeError, match="index 1") as error:
        await utils.get_tokens(["account-a", "account-b", "account-c"])

    assert isinstance(error.value.__cause__, ValueError)
    assert set(completed) == {"account-a", "account-b", "account-c"}
