from typer.testing import CliRunner

from weather_cli.main import app
from weather_cli.models import DataValidationError


def test_cli_handles_data_validation_error(monkeypatch):
    async def fake_fetch_weather(_city):
        raise DataValidationError("天气数据校验失败")

    monkeypatch.setattr("weather_cli.main.fetch_weather", fake_fetch_weather)

    runner = CliRunner()
    result = runner.invoke(app, ["get", "beijing"])

    assert result.exit_code == 0
    assert "数据异常，请稍后重试" in result.output
