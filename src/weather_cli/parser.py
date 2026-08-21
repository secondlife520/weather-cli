import json


class CityNotFoundError(Exception):
    """业务错误：城市不存在。"""


class NetworkError(Exception):
    """网络/服务器临时错误，已达到重试上限。"""


def parse_weather(json_str: str) -> float:
    """Parse wttr.in JSON text and return current temperature in Celsius.

    Expected format:
      {"current_condition": [{"temp_C": 25}]}

    wttr.in sometimes returns numeric strings like "25" rather than 25, so we
    accept both int/float and numeric strings.
    """
    if not isinstance(json_str, str):
        raise TypeError("json_str must be a JSON text string")

    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON: {exc.msg}") from exc

    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object")

    current = data.get("current_condition")
    if current is None:
        raise ValueError("Missing current_condition")
    if not isinstance(current, list) or not current:
        raise ValueError("current_condition must be a non-empty list")

    first = current[0]
    if not isinstance(first, dict):
        raise ValueError("current_condition[0] must be an object")

    if "temp_C" not in first:
        raise ValueError("Missing temp_C")

    temp = first["temp_C"]
    if isinstance(temp, bool):
        raise ValueError("temp_C must be a number")

    if isinstance(temp, str):
        try:
            temp = float(temp)
        except ValueError as exc:
            raise ValueError("temp_C must be a number") from exc
    elif not isinstance(temp, (int, float)):
        raise ValueError("temp_C must be a number")

    return float(temp)
