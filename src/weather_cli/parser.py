import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from .models import DataValidationError


class CityNotFoundError(Exception):
    """业务错误：城市不存在。"""


class NetworkError(Exception):
    """网络/服务器临时错误，已达到重试上限。"""


class _CurrentConditionModel(BaseModel):
    """用于对 wttr.in current_condition[0] 做局部校验的轻量模型。

    只校验 temp_C 字段（允许字符串数字被 coerced 为 float），并约束温度范围。
    """

    temp_C: float = Field(..., ge=-50, le=60)


def parse_weather(json_str: str) -> float:
    """解析 wttr.in 的 JSON 文本并返回当前温度（摄氏度，float）。

    行为：
    - 解析 JSON
    - 取 current_condition[0].temp_C
    - 采用 pydantic 进行类型/范围校验
    - 校验成功：返回 float
    - 校验失败：抛出 DataValidationError（业务错误，不让程序崩掉）
    """
    if not isinstance(json_str, str):
        raise TypeError("json_str must be a JSON text string")

    try:
        data: Any = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON: {exc.msg}") from exc

    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object")

    if "current_condition" not in data:
        raise ValueError("Missing current_condition")

    current = data.get("current_condition")
    if not current or not isinstance(current, list):
        raise ValueError("current_condition must be a non-empty list")

    first = current[0]
    if not isinstance(first, dict):
        raise ValueError("current_condition[0] must be an object")

    if "temp_C" not in first:
        raise ValueError("Missing temp_C")

    temp_raw = first["temp_C"]

    try:
        validated = _CurrentConditionModel.model_validate({"temp_C": temp_raw})
    except ValidationError as exc:
        raise DataValidationError(f"Invalid weather data: {exc}") from exc

    return float(validated.temp_C)
