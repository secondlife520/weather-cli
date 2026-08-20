import typer

# Create a Typer app that acts as a command group so subcommands like
# `weather-cli get --city beijing` are supported.
app = typer.Typer()

@app.callback()
def main():
    pass


@app.command()
def get(city: str = typer.Option(..., help="城市名")):
    """查询天气"""
    print(f"查询 {city} 的天气（暂时是假数据）")

if __name__ == "__main__":
    app()