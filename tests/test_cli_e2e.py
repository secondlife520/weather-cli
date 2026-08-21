from typer.testing import CliRunner
import httpx

from weather_cli.main import app


def test_cli_get_weather_e2e(monkeypatch):
    """End-to-end test: run the Typer CLI 'get' command with a mocked HTTP transport."""
    def handler(request: httpx.Request) -> httpx.Response:
        # Ensure request was made for the expected city
        assert "beijing" in str(request.url)
        payload = {
            "current_condition": [
                {"temp_C": "20", "FeelsLikeC": "21"}
            ]
        }
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)

    # Patch httpx.get to use our MockTransport-backed client
    monkeypatch.setattr(httpx, "get", lambda *args, **kwargs: httpx.Client(transport=transport).get(*args, **kwargs))

    runner = CliRunner()
    result = runner.invoke(app, ["get", "beijing"])

    assert result.exit_code == 0
    # Check CLI output contains temperature and city
    assert "beijing" in result.output
    assert "的温度是" in result.output
    assert "20" in result.output
