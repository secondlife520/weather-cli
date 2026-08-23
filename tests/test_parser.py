import json

import pytest

from weather_cli.models import DataValidationError
from weather_cli.parser import parse_weather


@pytest.mark.parametrize(
    "payload, expected",
    [
        ({"current_condition": [{"temp_C": 25}]}, 25.0),
        ({"current_condition": [{"temp_C": "25"}]}, 25.0),
        ({"current_condition": [{"temp_C": -5}]}, -5.0),
        ({"current_condition": [{"temp_C": 0}]}, 0.0),
        ({"current_condition": [{"temp_C": 12.5}]}, 12.5),
    ],
)
def test_parse_weather_valid(payload, expected):
    assert parse_weather(json.dumps(payload)) == expected


@pytest.mark.parametrize(
    "payload, exc_type, error_pattern",
    [
        ({"current_condition": [{}]}, ValueError, "Missing temp_C"),
        ({"current_condition": [{"temp_C": "abc"}]}, DataValidationError, "Invalid weather data"),
        ({"current_condition": [{"temp_C": 100}]}, DataValidationError, "Invalid weather data"),
        ({"current_condition": [{"temp_C": -100}]}, DataValidationError, "Invalid weather data"),
        ({}, ValueError, "Missing current_condition"),
        ([], ValueError, "JSON root must be an object"),
        ("not valid json", ValueError, "Invalid JSON"),
    ],
)
def test_parse_weather_invalid(payload, exc_type, error_pattern):
    if isinstance(payload, str):
        with pytest.raises(exc_type, match=error_pattern):
            parse_weather(payload)
    else:
        with pytest.raises(exc_type, match=error_pattern):
            parse_weather(json.dumps(payload))
