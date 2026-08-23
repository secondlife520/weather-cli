import httpx
import pytest

from weather_cli.async_client import fetch_weather


@pytest.mark.anyio
async def test_get_weather_ok():
    def handler(request: httpx.Request) -> httpx.Response:
        # The request.url when using AsyncClient with params becomes a URL object string
        assert str(request.url).startswith("https://wttr.in/beijing")
        payload = {
            "current_condition": [
                {
                    "temp_C": 25,
                    "FeelsLikeC": 26,
                }
            ]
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
        result = await fetch_weather("beijing")
    finally:
        monkeypatch.undo()

    assert result["city"] == "beijing"
    assert result["temp_C"] == 25
    assert result["feels_like_C"] == 26
    assert "raw" in result
