# Authentication

`MrktClient` accepts either an MRKT access token or a Telegram session. Keep
credentials out of source control and avoid printing tokens or authenticated
request headers.

## Access token

Pass an access token directly:

```python
from mrkts import MrktClient


async with MrktClient(
    token="YOUR_ACCESS_TOKEN",
    preload=("user",),
) as client:
    print(await client.user.me())
```

## Telegram session

The package uses Pyrogram to read the Telegram session and obtain an MRKT
token. It extracts `tgWebAppData` from either the URL query or its fragment.
The session file must already exist in `workdir`.

```python
from mrkts import MrktClient


async def main() -> None:
    client = await MrktClient.session(
        "my_telegram_session",
        workdir="./sessions",
        preload=("user",),
    )
    async with client:
        print(await client.user.me())
```

The session name is passed without the session-file extension. Protect both
the session file and its directory like a password.

## Telegram Web App init data

If your application already has Telegram Web App `init_data`, it can be
exchanged for an access token with `get_token`:

```python
from mrkts.auth import get_token
from mrkts import MrktClient


async def main() -> None:
    token = await get_token("TELEGRAM_WEB_APP_INIT_DATA")
    async with MrktClient(token=token, preload=("user",)) as client:
        print(await client.user.me())
```

`MrktClient.init_data(...)` also creates a client from init data.

## Session tokens and cookies

MRKT now issues a separate access token for each authorization session and
authenticates API requests with the `access_token` cookie. The `Authorization`
header carries the same raw token (without a `Bearer` prefix). A token is valid
for about three days, and an account keeps at most five active sessions; older
sessions are evicted and their tokens start returning `403`.

`MrktClient` sends both the raw `Authorization` token and the `access_token`
cookie. Clients created with `MrktClient.session(...)` or
`MrktClient.init_data(...)` also keep their Telegram credentials and
transparently re-authenticate once if the API reports an expired session
(`403` with `GUEST_CAPTCHA_REQUIRED`). A client constructed only from a static
`token=...` cannot refresh itself.

The auth request mirrors the mini-app payload: `data` (Telegram Web App init
data), `photo` when the Telegram user has a profile photo, and `appId: null`.
Telegram init data is also bound to the IP address that first exchanges it, so
reusing the same init data from a different proxy or network returns
`403 Forbid 4`. Fetch fresh init data when changing egress IP.

## Proxy

Pass a proxy URL to `MrktClient` or `MrktClient.session`:

```python
client = MrktClient(
    token="YOUR_ACCESS_TOKEN",
    proxy="http://127.0.0.1:8080",
    preload=("user",),
)
```

For Telegram sessions, use a proxy format supported by Pyrogram, such as
`socks5://host:port`.
