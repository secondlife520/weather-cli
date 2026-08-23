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
from .models import DataValidationError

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
        except DataValidationError as e:
            logger.error("天气数据校验失败（%s）: %s", city, e)
            typer.secho(f"{city}：数据异常，请稍后重试。", fg=typer.colors.RED, err=True)
            continue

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


if __name__ == "__main__":
    app()