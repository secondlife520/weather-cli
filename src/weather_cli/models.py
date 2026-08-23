# src/weather_cli/models.py
from pydantic import BaseModel, Field, ValidationError
from typing import Any, Dict


class DataValidationError(Exception):
    """上层用于捕获的数据验证错误（业务可识别）。"""
    pass


class WeatherResponse(BaseModel):
    city: str
    temperature: float = Field(ge=-50, le=60)   # 温度范围约束
    condition: str
    wind_speed: float = Field(ge=0)
    timestamp: str

    # 如果需要，可以添加自定义校验器/alias等