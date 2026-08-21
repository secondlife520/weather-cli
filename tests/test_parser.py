import json

import pytest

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
    "payload, error_pattern",
    [
        ({"current_condition": [{}]}, "Missing temp_C"),
        ({"current_condition": [{"temp_C": "abc"}]}, "temp_C must be a number"),
        ({}, "Missing current_condition"),
        ([], "JSON root must be an object"),
        ("not valid json", "Invalid JSON"),
    ],
)
def test_parse_weather_invalid(payload, error_pattern):
    if isinstance(payload, str):
        with pytest.raises(ValueError, match=error_pattern):
            parse_weather(payload)
    else:
        with pytest.raises(ValueError, match=error_pattern):
            parse_weather(json.dumps(payload))
