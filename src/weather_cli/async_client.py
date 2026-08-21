import asyncio
import json
import random
from urllib.parse import quote

import httpx

from .parser import parse_weather


class CityNotFoundError(Exception):
    """业务错误：城市不存在。"""


class NetworkError(Exception):
    """网络/服务器临时错误，重试用尽后抛出。"""


async def fetch_weather(
    city: str,
    *,
    timeout: float = 5.0,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    user_agent: str = "weather-cli/0.1 (+https://example.com)",
):
    """异步请求 wttr.in，返回解析后的天气字典。"""
    safe_city = quote(city, safe="")
    url = f"https://wttr.in/{safe_city}"
    params = {"format": "j1"}
    headers = {"User-Agent": user_agent}

    attempt = 0
    while attempt < max_attempts:
        attempt += 1
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(timeout)) as client:
                resp = await client.get(url, params=params, headers=headers)

            status = resp.status_code

            if status == 429 or 500 <= status < 600:
                if attempt >= max_attempts:
                    raise NetworkError(f"{city}: server returned {status} after {attempt} attempts")
                delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0, 1)
                await asyncio.sleep(delay)
                continue

            if 400 <= status < 500:
                raise CityNotFoundError(f"{city}: client error {status}")

            try:
                data = resp.json()
            except ValueError:
                text = resp.text.lower()
                if any(keyword in text for keyword in ("unknown location", "not found", "unable to find", "sorry", "no city")):
                    raise CityNotFoundError(f"{city}: location not found (non-json response)")
                raise RuntimeError(f"{city}: response is not valid JSON")

            # parse_weather accepts JSON text, so convert dict back to JSON text
            temp_c = parse_weather(json.dumps(data))
            current = data.get("current_condition") or []
            feels_like = None
            if current and isinstance(current, list):
                item = current[0]
                feels_like = item.get("FeelsLikeC")

            return {"city": city, "temp_C": temp_c, "feels_like_C": feels_like, "raw": data}

        except httpx.RequestError as exc:
            if attempt >= max_attempts:
                raise NetworkError(f"{city}: network error after {attempt} attempts: {exc}") from exc
            delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0, 1)
            await asyncio.sleep(delay)
            continue
        except (CityNotFoundError, NetworkError):
            raise
        except Exception:
            raise

    raise NetworkError(f"{city}: failed after {max_attempts} attempts")
