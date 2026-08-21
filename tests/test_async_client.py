import asyncio

import httpx
import pytest

from weather_cli.async_client import CityNotFoundError, NetworkError, fetch_weather


@pytest.mark.anyio
async def test_fetch_weather_ok():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).startswith("https://wttr.in/")
        assert request.headers.get("User-Agent", "").startswith("weather-cli/")
        payload = {
            "current_condition": [
                {"temp_C": "20", "FeelsLikeC": "21"}
            ]
        }
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)

    class PatchedAsyncClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

        async def get(self, url, *args, **kwargs):
            # Build a real request preserving the caller-supplied headers and params
            req = httpx.Request("GET", url, params=kwargs.get("params"), headers=kwargs.get("headers"))
            return await transport.handle_async_request(req)

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(httpx, "AsyncClient", PatchedAsyncClient)
    try:
        result = await fetch_weather("beijing")
    finally:
        monkeypatch.undo()

    assert result["city"] == "beijing"
    assert result["temp_C"] == 20.0
    assert result["feels_like_C"] == "21"
    assert result["raw"]["current_condition"][0]["temp_C"] == "20"


@pytest.mark.anyio
async def test_fetch_weather_city_not_found():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="unknown location")

    transport = httpx.MockTransport(handler)

    class PatchedAsyncClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

        async def get(self, url, *args, **kwargs):
            req = httpx.Request("GET", url, params=kwargs.get("params"), headers=kwargs.get("headers"))
            return await transport.handle_async_request(req)

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(httpx, "AsyncClient", PatchedAsyncClient)
    try:
        with pytest.raises(CityNotFoundError):
            await fetch_weather("bad-city")
    finally:
        monkeypatch.undo()


@pytest.mark.anyio
async def test_fetch_weather_retries_on_server_error():
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] < 3:
            return httpx.Response(500, text="internal error")
        payload = {
            "current_condition": [{"temp_C": "15", "FeelsLikeC": "16"}]
        }
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)

    class PatchedAsyncClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

        async def get(self, url, *args, **kwargs):
            req = httpx.Request("GET", url, params=kwargs.get("params"), headers=kwargs.get("headers"))
            return await transport.handle_async_request(req)

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(httpx, "AsyncClient", PatchedAsyncClient)
    try:
        result = await fetch_weather("beijing", base_delay=0.01, max_attempts=3)
    finally:
        monkeypatch.undo()

    assert result["temp_C"] == 15.0
    assert attempts["count"] == 3


@pytest.mark.anyio
async def test_fetch_weather_raises_after_network_failures():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("simulated network down")

    transport = httpx.MockTransport(handler)

    class PatchedAsyncClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

        async def get(self, url, *args, **kwargs):
            raise httpx.ConnectError("simulated network down")

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(httpx, "AsyncClient", PatchedAsyncClient)
    try:
        with pytest.raises(NetworkError):
            await fetch_weather("beijing", base_delay=0.01, max_attempts=3)
    finally:
        monkeypatch.undo()
