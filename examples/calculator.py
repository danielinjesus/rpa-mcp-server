# Drives Windows Calculator through the MCP server, the way an agent would.
#   uv run python examples/calculator.py [screenshot.png]
import asyncio
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
WINDOW = "regex:^(Calculator|계산기)$"


async def main():
    subprocess.Popen(["calc.exe"])
    await asyncio.sleep(3)
    server = StdioServerParameters(command=sys.executable, args=[str(ROOT / "server.py")], cwd=str(ROOT))
    async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
        await session.initialize()

        async def call(tool, **args):
            text = (await session.call_tool(tool, args)).content[0].text
            print(f"> {tool}({', '.join(f'{k}={v!r}' for k, v in args.items())})\n{text}\n")
            return text

        await call("windows_control", locator=WINDOW)
        await call("windows_get_elements", locator="type:Button")
        for button in ("clearButton", "num9Button", "num6Button", "plusButton", "num4Button", "equalButton"):
            await call("windows_click", locator=f"id:{button}")
        result = await call("windows_get_value", locator="id:CalculatorResults")
        if len(sys.argv) > 1:
            await call("windows_screenshot", filename=str(Path(sys.argv[1]).resolve()))
        await call("windows_close")
        if not result.endswith("100"):
            sys.exit(f"expected 96 + 4 = 100, got: {result}")
        print("OK: 96 + 4 = 100")


asyncio.run(main())
