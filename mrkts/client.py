"""Main object of MRKT client"""

import asyncio
from importlib import import_module
import json
import keyword
import random
import urllib.parse
from collections.abc import Callable, Mapping
from typing import Any, TypeVar

from aiohttp import ClientSession, DummyCookieJar

from .auth import get_token, refresh_token

_Result = TypeVar("_Result")

_preloads = {
    "market": (".market.client", "MarketClient"),
    "steam": (".steam.client", "SteamClient"),
    "user": (".user", "User"),
}

_default_aliases = {
    "gifts": "market.gifts",
    "orders": "market.orders",
    "offers": "market.offers",
}


class MrktClient:
    def __init__(
        self,
        token: str | None = None,
        *,
        session: str | None = None,
        init_data: str | None = None,
        preload: tuple[str, ...] = tuple(_preloads),
        aliasing: bool = True,
        aliases: Mapping[str, str] | None = None,
        workdir: str = ".",
        proxy: str | None = None,
        headers: dict | None = None,
    ):
        self.token = token
        self._session = session
        self._init_data = init_data
        self.workdir = workdir
        self.proxy = proxy
        self.headers = headers if headers is not None else {}
        self._closed = False
        self.http: ClientSession | None = None
        self.web: ClientSession | None = None

        for name in preload or []:
            self._preload(name)

        self._configure_aliases(aliasing, aliases)

    def _setup_http(self):
        chrome, edge = random.randint(120, 145), random.randint(120, 145)

        headers = {
            "accept": "application/json, text/plain, */*",
            "accept-encoding": "gzip, deflate",
            "accept-language": "ru,en;q=0.9,en-GB;q=0.8,en-US;q=0.7",
            "content-type": "application/json",
            "origin": "https://cdn.tgmrkt.io",
            "priority": "u=1, i",
            "referer": "https://cdn.tgmrkt.io/",
            "sec-ch-ua": f'"Not=A?Brand";v="8", "Chromium";v="{chrome}", "Microsoft Edge";v="{edge}"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": random.choice(['"Windows"', '"macOS"', '"Linux"']),
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-site",
            "sec-fetch-storage-access": "active",
            "user-agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome}.0.0.0 Safari/537.36 Edg/{edge}.0.0.0",
        }
        if self.token:
            headers["authorization"] = self.token
            headers["cookie"] = f"access_token={self.token}"
        headers.update(self.headers)
        self.headers = headers

        self.http = ClientSession(
            base_url="https://api.tgmrkt.io/api/v1/",
            headers=self.headers,
            proxy=self.proxy,
            cookie_jar=DummyCookieJar(),
        )
        self._setup_auth_refresh()
        self._closed = False

    def _setup_auth_refresh(self):
        request = self.http._request
        lock = asyncio.Lock()

        async def request_with_refresh(method, url, **kwargs):
            response = await request(method, url, **kwargs)
            if response.status != 403 or not (self._session or self._init_data):
                return response

            body = await response.read()
            text = body.decode("utf-8", errors="ignore")
            if "GUEST_CAPTCHA_REQUIRED" not in text and "Forbid 3" not in text:
                return response

            token_before = self.token
            async with lock:
                if self.token == token_before:
                    if self._session:
                        token = await refresh_token(
                            session=self._session,
                            workdir=self.workdir,
                            proxy=self.proxy,
                        )
                    else:
                        token = await get_token(
                            self._init_data,
                            proxy=self.proxy,
                        )
                    self.set_token(token)

            if not self.token or self.token == token_before:
                return response

            response.release()
            headers = kwargs.get("headers")
            if headers is not None:
                headers = dict(headers)
                headers["authorization"] = self.token
                headers["cookie"] = f"access_token={self.token}"
                kwargs["headers"] = headers
            return await request(method, url, **kwargs)

        self.http._request = request_with_refresh

    async def auth(self, tgWebAppData: str) -> str:
        if self.http is None or self.http.closed:
            self._setup_http()
        payload = {"data": tgWebAppData, "appId": None}
        try:
            params = urllib.parse.parse_qs(tgWebAppData)
            user = json.loads(params["user"][0])
            photo = user.get("photo_url") if isinstance(user, dict) else None
            if photo:
                payload["photo"] = photo
        except (KeyError, IndexError, TypeError, ValueError):
            pass
        response = await self.http.post("auth", json=payload)
        response.raise_for_status()
        data = await response.json()
        token = data.get("token") if isinstance(data, dict) else None
        if not token:
            raise ValueError("Auth response did not contain a token")
        self._init_data = tgWebAppData
        self.set_token(token)
        return token

    async def start(self) -> "MrktClient":
        if not self.token and self._session:
            self.token = await refresh_token(session=self._session, workdir=self.workdir, proxy=self.proxy)
        if self.token and (self.http is None or self.http.closed):
            self._setup_http()
        return self

    @classmethod
    async def session(
        cls,
        session: str,
        *,
        workdir: str = ".",
        proxy: str | None = None,
        **kwargs,
    ):
        token = await refresh_token(session, workdir=workdir, proxy=proxy)
        return cls(
            token=token,
            session=session,
            workdir=workdir,
            proxy=proxy,
            **kwargs,
        )

    @classmethod
    async def init_data(
        cls,
        init_data: str,
        *,
        workdir: str = ".",
        proxy: str | None = None,
        **kwargs,
    ) -> "MrktClient":
        token = await get_token(init_data, proxy=proxy)
        return cls(
            token=token,
            init_data=init_data,
            workdir=workdir,
            proxy=proxy,
            **kwargs,
        )

    def set_token(self, token: str) -> None:
        self.token = token
        self.headers["authorization"] = token
        self.headers["cookie"] = f"access_token={token}"

        if self.http is None or self.http.closed:
            self._setup_http()
        else:
            self.http.headers.update({
                "authorization": token,
                "cookie": f"access_token={token}",
            })

    def exec(
        self,
        workflow: Callable[..., _Result],
        *args: Any,
        **kwargs: Any,
    ) -> _Result:
        """Call a standalone workflow with this client as its first argument."""
        return workflow(self, *args, **kwargs)

    def _preload(self, name: str) -> None:
        try:
            module_name, class_name = _preloads[name]
        except KeyError:
            raise ValueError(f"Unknown preload: {name!r}") from None

        module = import_module(module_name, package=__package__)
        cls = getattr(module, class_name)

        setattr(self, name, cls(self))

    def _configure_aliases(
        self,
        aliasing: bool,
        aliases: Mapping[str, str] | None,
    ) -> None:
        configured = (
            {
                name: path
                for name, path in _default_aliases.items()
                if hasattr(self, path.split(".", maxsplit=1)[0])
            }
            if aliasing
            else {}
        )

        if aliases is not None:
            if not isinstance(aliases, Mapping):
                raise TypeError("aliases must be a mapping of names to client paths")
            configured.update(aliases)

        resolved = []
        for name, path in configured.items():
            if (
                not isinstance(name, str)
                or not name.isidentifier()
                or keyword.iskeyword(name)
            ):
                raise ValueError(f"Invalid client alias name: {name!r}")
            if hasattr(self, name):
                raise ValueError(
                    f"Client alias {name!r} conflicts with an existing attribute"
                )
            if not isinstance(path, str) or not path:
                raise ValueError(f"Invalid target for client alias {name!r}: {path!r}")

            target = self
            for part in path.split("."):
                if not part:
                    raise ValueError(
                        f"Invalid target for client alias {name!r}: {path!r}"
                    )
                try:
                    target = getattr(target, part)
                except AttributeError:
                    raise ValueError(
                        f"Client alias {name!r} targets unavailable path {path!r}; "
                        "check preload and the path"
                    ) from None
            resolved.append((name, target))

        for name, target in resolved:
            setattr(self, name, target)

    async def __aenter__(self):
        return await self.start()

    async def __aexit__(self, *args):
        await self.close()

    async def close(self):
        if self.http is not None and not self.http.closed:
            await self.http.close()
        self._closed = True