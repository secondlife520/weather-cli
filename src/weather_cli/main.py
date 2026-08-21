import asyncio
import json
import logging
import typer
from typing import List, Optional
import httpx
import time
import random
from .async_client import CityNotFoundError, NetworkError, fetch_weather
from .parser import parse_weather
from .deepseek_client import call_deepseek, DeepSeekError

# Configure logging (default level INFO). Levels: DEBUG < INFO < WARNING < ERROR < CRITICAL
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Create a Typer app that acts as a command group so subcommands like
# `weather-cli get --city beijing` are supported.
app = typer.Typer(help="示例：位置参数、选项、以及多值参数")

@app.callback()
def main(debug: bool = typer.Option(False, "--debug", help="Enable debug logging")):
    if debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Debug logging enabled")


@app.command()
def get(cities: Optional[List[str]] = typer.Argument(None, help="多个位置城市")):
    """查询天气"""
    logger.debug("entered get(), cities=%s", cities)
    # Typer/Click performs argument parsing before calling this function.
    # If `cities` was required (Argument(...)) and not provided, Click would exit
    # before this function runs, so a try/except inside the function cannot catch
    # that. To provide a friendly message instead of a hard parsing error,
    # accept an optional value and validate at runtime here.
    if not cities:
        # Friendly prompt when nothing was provided
        typer.secho("请输入城市列表", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

    for city in cities:
        try:
            logger.info("查询 %s 的天气（开始）", city)
            weather_data = asyncio.run(fetch_weather(city))
            print(f"{city} 的温度是：{weather_data['temp_C']}度")
            logger.info("查询 %s 的天气（结束）", city)

        except CityNotFoundError:
            # 业务：城市不存在 -> 跳过
            typer.secho(f"{city}：城市不存在，跳过。", fg=typer.colors.YELLOW)
            continue

        except NetworkError as e:
            # 网络/服务器短暂故障 -> 重试结束后仍失败，按要求跳过
            typer.secho(f"{city}：网络/服务器错误，已重试达上限，跳过。原因: {e}", fg=typer.colors.RED, err=True)
            continue

        except Exception as e:
            # 其它未预期错误，记录并跳过（不要退出整个 CLI）
            logger.exception("查询 %s 时发生未预期错误", city)
            typer.secho(f"{city}：查询时遇到错误（跳过）：{e}", fg=typer.colors.RED, err=True)
            continue


@app.command()
def deepseek(
    prompt: str = typer.Argument(..., help="要发送给 DeepSeek 的消息"),
    api_key_path: Optional[str] = typer.Option(None, help="API key 文件路径，默认 notes/api-keys.txt"),
    timeout: float = typer.Option(30.0, help="请求超时（秒）"),
):
    """调用 DeepSeek Chat 完成接口并打印响应文本（不会把 key 写入日志）。"""
    try:
        result = call_deepseek(prompt, api_key_path=api_key_path, timeout=timeout)
        typer.secho(result, fg=typer.colors.GREEN)
    except DeepSeekError as e:
        logger.error("DeepSeek 调用失败: %s", e)
        typer.secho(f"DeepSeek 调用失败：{e}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
            


def fetch_weather_sync(city: str, timeout: float = 5.0, retries: int = 2, retry_delay: float = 1.0) -> dict:
    """
    请求 wttr.in 的 j1 JSON 数据并实现重试逻辑。
    - 对网络级错误（httpx.RequestError）或服务器 5xx 重试 retries 次（包含第一次）。
    - 对 4xx / 明确的“城市不存在” 不重试，抛 CityNotFoundError。
    - 解析失败（非 JSON）视为不可重试的错误。
    返回：解析后的 dict（包含 temp_C 等）
    抛出：
      CityNotFoundError -> 城市不存在（调用方应跳过）
      NetworkError -> 重试用尽仍失败（调用方应跳过或记录）
      RuntimeError/其他 -> 不可预期错误
    """
    url = f"https://wttr.in/{city}?format=j1"
    headers = {"User-Agent": "weather-cli/0.1 (+https://example.com)"}

    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            logger.debug("请求 %s（尝试 %d/%d）", city, attempt, retries)
            resp = httpx.get(url, headers=headers, timeout=timeout)

            # 先处理 4xx：通常是客户端/资源问题 -> 不重试
            if 400 <= resp.status_code < 500:
                logger.info("请求 %s 返回客户端错误 %d，视为城市不存在或参数错误", city, resp.status_code)
                # 可进一步检查具体是 404 决定是否 city not found，或其它 4xx 视作参数错误
                raise CityNotFoundError(f"城市不存在（HTTP {resp.status_code}）")

            # 5xx 视为服务器临时错误 -> 重试
            if 500 <= resp.status_code < 600:
                logger.warning("请求 %s 返回服务器错误 %d（尝试 %d/%d）", city, resp.status_code, attempt, retries)
                last_exc = RuntimeError(f"服务器错误 {resp.status_code}")
                if attempt == retries:
                    raise NetworkError(f"请求 {city} 达到重试上限（服务器错误 {resp.status_code}）")
                # 等待并重试，添加少量抖动避免洪峰
                time.sleep(retry_delay + random.uniform(0, 1))
                continue
            try:
                data = resp.json()
            except ValueError as exc:
                text = resp.text.lower()
                if any(keyword in text for keyword in ("unknown location", "not found", "unable to find", "sorry", "no city")):
                    raise CityNotFoundError("城市不存在（响应内容）") from exc
                raise RuntimeError("解析响应为 JSON 时出错") from exc

            temp_c = parse_weather(json.dumps(data))
            feels_like = None
            current = data.get("current_condition") or []
            if current and isinstance(current, list):
                item = current[0]
                feels_like = item.get("FeelsLikeC")

            return {"city": city, "temp_C": temp_c, "feels_like_C": feels_like, "raw": data}


        except CityNotFoundError:
            # 业务错误，不重试，直接向上抛（让调用方跳过）
            raise
        except httpx.RequestError as exc:
            # 网络层错误（连接、DNS、超时等）—可重试
            last_exc = exc
            logger.warning("网络错误请求 %s（尝试 %d/%d）：%s", city, attempt, retries, exc)
            if attempt == retries:
                # 重试用尽，抛 NetworkError 让调用方跳过
                raise NetworkError(f"请求 {city} 网络错误，达到重试上限: {exc}") from exc
            time.sleep(retry_delay + random.uniform(0, 1))
            continue
        except NetworkError:
            # 明确抛出的 NetworkError（也可合并上面逻辑），向上抛
            raise
        except Exception as exc:
            # 其它未预料异常（RuntimeError/解析错误等），不做重试（也可以根据需要调整）
            logger.exception("请求 %s 时发生未预期错误：%s", city, exc)
            raise

    # 如果循环结束仍没有返回，则抛出最后的异常
    if isinstance(last_exc, Exception):
        raise RuntimeError(f"请求 {city} 失败: {last_exc}") from last_exc
    raise RuntimeError("未知错误")




if __name__ == "__main__":
    app()                       