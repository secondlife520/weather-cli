from typer.testing import CliRunner
import httpx

from weather_cli.main import app


def test_cli_get_weather_e2e(monkeypatch):
    """End-to-end test: run the Typer CLI 'get' command with a mocked HTTP transport."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert "beijing" in str(request.url)
        payload = {
            "current_condition": [
                {"temp_C": "20", "FeelsLikeC": "21"}
            ]
        }
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)

    class PatchedAsyncClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs.setdefault("transport", transport)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", PatchedAsyncClient)

    runner = CliRunner()
    result = runner.invoke(app, ["get", "beijing"])

    assert result.exit_code == 0
    assert "beijing" in result.output
    assert "的温度是" in result.output
    assert "20" in result.output
