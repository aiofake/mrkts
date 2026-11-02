import pytest

from mrkts.user import User

from .conftest import FakeHTTP, FakeResponse


@pytest.mark.asyncio
async def test_auto_withdraw_awaits_account_data_and_uses_saved_wallet():
    http = FakeHTTP([FakeResponse({"withdrawn": True})])
    user = User(type("Client", (), {"http": http})())

    async def balance():
        return {"balance": {"hard": 123}}

    async def me():
        return {"wallet": {"ton": "saved-wallet"}}

    user.balance = balance
    user.me = me

    result = await user.autoWithdraw()

    assert result == {"withdrawn": True}
    assert http.requests == [
        (
            "POST",
            "wallet/withdraw/tons",
            {"json": {"nanoTONs": 123, "wallet": "saved-wallet"}},
        )
    ]


@pytest.mark.asyncio
async def test_auto_withdraw_does_not_send_if_wallet_is_missing():
    http = FakeHTTP()
    user = User(type("Client", (), {"http": http})())

    async def me():
        return {"wallet": {}}

    user.me = me

    with pytest.raises(ValueError, match="saved TON wallet"):
        await user.autoWithdraw(100)

    assert http.requests == []


@pytest.mark.asyncio
async def test_auto_withdraw_rejects_missing_balance_without_sending():
    http = FakeHTTP()
    user = User(type("Client", (), {"http": http})())

    async def balance():
        return {"balance": None}

    user.balance = balance

    with pytest.raises(ValueError, match="withdrawable balance"):
        await user.autoWithdraw()

    assert http.requests == []
