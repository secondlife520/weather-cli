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
    """查询天气（并发，整体超时 10 秒）

    说明：命令函数保持同步以兼容 Typer/Click 的调用方式；实际查询在内部并发执行。
    总耗时（所有城市）被限制为 10 秒，超时的任务会被取消并标记为跳过。
    """
    logger.debug("entered get(), cities=%s", cities)
    if not cities:
        typer.secho("请输入城市列表", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

    total_timeout = 10.0  # seconds (总耗时限制)

    async def _fetch_and_handle(city: str):
        try:
            logger.info("查询 %s 的天气（开始）", city)
            weather_data = await fetch_weather(city)
            print(f"{city} 的温度是：{weather_data['temp_C']}度")
            logger.info("查询 %s 的天气（结束）", city)
            return (city, "ok")
        except DataValidationError as e:
            logger.error("天气数据校验失败（%s）: %s", city, e)
            typer.secho(f"{city}：数据异常，请稍后重试。", fg=typer.colors.RED, err=True)
            return (city, "data_error")
        except CityNotFoundError:
            typer.secho(f"{city}：城市不存在，跳过。", fg=typer.colors.YELLOW)
            return (city, "not_found")
        except NetworkError as e:
            typer.secho(f"{city}：网络/服务器错误，已重试达上限，跳过。原因: {e}", fg=typer.colors.RED, err=True)
            return (city, "network_error")
        except Exception as e:
            logger.exception("查询 %s 时发生未预期错误", city)
            typer.secho(f"{city}：查询时遇到错误（跳过）：{e}", fg=typer.colors.RED, err=True)
            return (city, "other_error")

    async def _run_all():
        tasks = {asyncio.create_task(_fetch_and_handle(city)): city for city in cities}
        done, pending = await asyncio.wait(tasks.keys(), timeout=total_timeout)

        # 处理已完成
        for fut in done:
            try:
                fut.result()
            except Exception:
                # 已在 _fetch_and_handle 内捕获并记录，忽略这里的异常
                pass

        # 取消未完成任务并报告超时
        if pending:
            for p in pending:
                p.cancel()
            pending_cities = [tasks[p] for p in pending]
            for city in pending_cities:
                typer.secho(f"{city}：请求超时，已跳过。", fg=typer.colors.RED, err=True)

    try:
        asyncio.run(_run_all())
    except Exception as e:
        # asyncio.run 可能抛出 CancellationError/TimeoutError 等；记录并友好提示
        logger.exception("运行天气查询时发生错误: %s", e)
        typer.secho("执行过程中发生错误，请稍后重试。", fg=typer.colors.RED, err=True)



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