import pytest
from pydantic import ValidationError

from weather_cli.models import WeatherResponse


@pytest.mark.parametrize(
    "payload, should_raise",
    [
        ({"city": "beijing", "temperature": 25, "condition": "Sunny", "wind_speed": 5, "timestamp": "2026-08-21T15:00:00Z"}, False),
        ({"city": "beijing", "temperature": -10, "condition": "Cloudy", "wind_speed": 0, "timestamp": "2026-08-21T15:00:00Z"}, False),
        ({"city": "beijing", "temperature": 100, "condition": "Hot", "wind_speed": 5, "timestamp": "2026-08-21T15:00:00Z"}, True),
        ({"city": "beijing", "temperature": "not-a-number", "condition": "Hot", "wind_speed": 5, "timestamp": "2026-08-21T15:00:00Z"}, True),
        ({"city": "beijing", "temperature": 20, "wind_speed": 5, "timestamp": "2026-08-21T15:00:00Z"}, True),
    ],
)
def test_weather_response_validation(payload, should_raise):
    if should_raise:
        with pytest.raises(ValidationError):
            WeatherResponse.model_validate(payload)
    else:
        model = WeatherResponse.model_validate(payload)
        assert isinstance(model, WeatherResponse)
