import logging
import typer
from typing import List, Optional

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

    # Proceed normally when cities were provided
    for city in cities:
        try:
            logger.info("查询 %s 的天气（开始）", city)
            print(f"{city} 的温度是：25度")
            logger.info("查询 %s 的天气（结束）", city)
        except Exception as e:
            logger.exception("查询 %s 时发生错误", city)
            typer.secho(f"查询 {city} 时发生错误: {e}", fg=typer.colors.RED, err=True)
            # continue to next city rather than aborting everything
            continue
if __name__ == "__main__":
    app()                       