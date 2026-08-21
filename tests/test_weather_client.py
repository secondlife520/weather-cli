import httpx
import pytest

from weather_cli.main import fetch_weather_sync


def test_get_weather_ok(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://wttr.in/beijing?format=j1"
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

    # 关键：强制让 httpx.get() 使用这个 transport
    # 这里假设你在代码里使用的是 httpx.Client()
    # 如果你的实现里是 httpx.get(...)，则需要 monkeypatch httpx.get
    monkeypatch.setattr(httpx, "get", lambda *args, **kwargs: httpx.Client(transport=transport).get(*args, **kwargs))

    result = fetch_weather_sync("beijing")

    assert result["city"] == "beijing"
    assert result["temp_C"] == 25  # numeric temperature expected
    assert result["feels_like_C"] == 26
    assert "raw" in result