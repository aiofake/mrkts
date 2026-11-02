class FakeResponse:
    def __init__(self, data=None, error=None):
        self.data = data
        self.error = error

    def raise_for_status(self):
        if self.error is not None:
            raise self.error

    async def json(self):
        return self.data


class FakeHTTP:
    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.requests = []
        self.headers = {}
        self.closed = False

    def _response(self, method, path, **kwargs):
        self.requests.append((method, path, kwargs))
        return self.responses.pop(0)

    async def get(self, path, **kwargs):
        return self._response("GET", path, **kwargs)

    async def post(self, path, **kwargs):
        return self._response("POST", path, **kwargs)

    async def close(self):
        self.closed = True
