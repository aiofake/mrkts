# Client lifecycle

`MrktClient` owns the authenticated `aiohttp.ClientSession`. Enter the client
context before making requests and let it close the session when finished.

```python
import asyncio

from mrkts import MrktClient


async def main() -> None:
    async with MrktClient(
        token="YOUR_ACCESS_TOKEN",
        preload=("market", "user", "steam"),
    ) as client:
        me = await client.user.me()
        inventory = await client.market.gifts.inventory(count=10)
        print(me, inventory)


asyncio.run(main())
```

## Preloaded modules

All modules are attached by default. Set `preload` to any combination of:

| Name | Available as |
| --- | --- |
| `"market"` | `client.market` |
| `"steam"` | `client.steam` |
| `"user"` | `client.user` |

```python
client = MrktClient(token="YOUR_ACCESS_TOKEN", preload=("market", "user"))
```

The market components are also available directly on the client by default:
`client.gifts`, `client.orders`, and `client.offers` refer to the same objects as
`client.market.gifts`, `client.market.orders`, and `client.market.offers`.
Set `aliasing=False` to disable these shortcuts. User-defined aliases map a
client attribute name to a path relative to the client:

```python
client = MrktClient(
    token="YOUR_ACCESS_TOKEN",
    preload=("market", "steam"),
    aliases={
        "gift_api": "market.gifts",
        "cs2_skins": "steam.cs2.skins",
    },
)
```

Alias targets must be available from the selected `preload` modules, and alias
names cannot replace existing client attributes. Custom aliases can be used
with `aliasing=False`.

If a required module was not preloaded, create a new client with the desired
`preload` values.

## Explicit lifecycle

Context managers are recommended. When a context manager is not suitable,
start and close the client explicitly:

```python
client = MrktClient(token="YOUR_ACCESS_TOKEN", preload=("user",))
await client.start()
try:
    profile = await client.user.me()
finally:
    await client.close()
```

Starting a client with `session=...` refreshes its access token from that
Telegram session. The session-based helper is described in
[Authentication](authentication.md).

## Object layout

```text
MrktClient
├── market
│   ├── gifts
│   ├── orders
│   └── offers
├── steam
│   └── cs2
│       └── skins
└── user
```

See the [API reference](../api/gifts.md) for module-specific examples.
