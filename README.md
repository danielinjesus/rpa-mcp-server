# RPA MCP Server

**Give an AI agent hands on a Windows desktop.** Many business apps have no API. This MCP server lets an agent such as Claude Code find their buttons and fields through Windows UI Automation, then click, type and read them.

<img src="docs/calculator.png" alt="Windows Calculator showing 96 + 4 = 100, entered through the MCP server" width="260">

*Windows Calculator, driven by [`examples/calculator.py`](examples/calculator.py) through the MCP server. No screen coordinates.*

## Why I built it

I delivered RPA projects with ProcessRobot, WinAutomation and Power Automate. In those tools a person records every selector by hand. Here the agent reads the UI tree and works the selector out itself.

## Quick start

Windows 10/11, Python 3.10+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/danielinjesus/rpa-mcp-server
cd rpa-mcp-server
uv sync
uv run python examples/calculator.py
```

Add it to Claude Code:

```bash
claude mcp add rpa-tools -- uv --directory C:\path\to\rpa-mcp-server run python server.py
```

Then ask: *"Open Calculator and work out 96 + 4."*

## Tools

| Step | Tools |
|---|---|
| Find | `windows_list_windows` `windows_print_tree` `windows_get_elements` `windows_get_element` |
| Act | `windows_run` `windows_control` `windows_click` `windows_type` `windows_set_value` `windows_send_keys` `windows_close` |
| Check | `windows_get_value` `windows_screenshot` |

Elements are found by `id:`, `name:`, `type:`, `class:` or `regex:`, and can be chained: `name:Calculator > id:num5Button`. When a call fails, the error tells the agent which tool to try next.

## How it works

```
Claude Code / any MCP client ──stdio──► server.py (FastMCP) ──► tools/windows.py ──► pywinauto ──► Windows UI Automation
```

## Limits

- The agent gets real control of your desktop. Watch it, and use a test machine or VM for anything sensitive.
- One active window at a time.
- An app that is still starting can miss input. Read the value back after acting, as the example does.
- `windows_type` uses pywinauto key syntax, so `+ ^ % { } ( )` are special keys. Use `windows_set_value` for plain text.
- An MVP: tested on Windows 11 with Calculator, not run in production.

## Tests

`uv run pytest`: needs no desktop app.

---

Built with Claude Code by [Daun (Daniel) Lee](https://github.com/danielinjesus), who helps teams adopt AI agents. More live demos: [copilot.cloudaimarket.com](https://copilot.cloudaimarket.com)
