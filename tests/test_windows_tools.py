# Runs anywhere: pywinauto is only imported when a tool touches the desktop, so fakes are enough here.
import asyncio
from types import SimpleNamespace

import pytest
from mcp.server.fastmcp import FastMCP

from tools import windows


class FakeElement:
    def __init__(self, control_type, name="", automation_id="", children=()):
        self.element_info = SimpleNamespace(
            control_type=control_type, name=name, automation_id=automation_id, class_name="",
            enabled=True, visible=True, rectangle=None)
        self._children = list(children)
        self.invoked = 0
        self.iface_invoke = SimpleNamespace(Invoke=self._invoke)

    def _invoke(self):
        self.invoked += 1

    def children(self):
        return self._children

    def descendants(self, control_type=None, title=None):
        found = []
        for child in self._children:
            info = child.element_info
            if control_type in (None, info.control_type) and title in (None, info.name):
                found.append(child)
            found += child.descendants(control_type=control_type, title=title)
        return found

    def window_text(self):
        return self.element_info.name


class FakeSpec:
    # Like pywinauto: a window specification can search for children, a resolved wrapper cannot.
    def __init__(self, window):
        self._window = window

    def child_window(self, auto_id=None, title=None):
        for child in self._window.children():
            info = child.element_info
            if auto_id in (None, info.automation_id) and title in (None, info.name):
                return SimpleNamespace(wrapper_object=lambda: child)
        raise LookupError("no such element")


@pytest.fixture
def calculator(monkeypatch):
    five = FakeElement("Button", "Five", "num5Button")
    window = FakeElement("Window", "Calculator", children=[FakeElement("Text", "0", "result"), five])
    window.handle = 42
    desktop = SimpleNamespace(window=lambda handle: FakeSpec({42: window}[handle]))
    monkeypatch.setattr(windows, "_active_window", window)
    monkeypatch.setattr(windows, "_desktop", desktop)
    return SimpleNamespace(window=window, five=five)


@pytest.fixture
def call():
    mcp = FastMCP("test")
    windows.register(mcp)

    def _call(name, **args):
        result = asyncio.run(mcp.call_tool(name, args))
        content = result[0] if isinstance(result, tuple) else result
        return content[0].text
    _call.tools = asyncio.run(mcp.list_tools())
    return _call


@pytest.mark.parametrize("segment, expected", [
    ("id:num5Button", {"auto_id": "num5Button"}),
    ("name:Five", {"title": "Five"}),
    ("type:Button", {"control_type": "Button"}),
    ("class:Notepad", {"class_name": "Notepad"}),
    ("regex:Calc.*", {"title_re": "Calc.*"}),
    (" Calculator ", {"title": "Calculator"}),
])
def test_locator_segments(segment, expected):
    assert windows._parse_locator(segment) == expected


def test_every_tool_is_registered_and_described(call):
    assert len(call.tools) == 13
    assert all(t.name.startswith("windows_") and t.description for t in call.tools)


def test_tree_shows_ids_and_respects_depth(call, calculator):
    assert "(id: num5Button)" in call("windows_print_tree", depth=1)
    assert "num5Button" not in call("windows_print_tree", depth=0)


def test_click_prefers_the_invoke_pattern(call, calculator):
    assert call("windows_click", locator="id:num5Button") == "Invoked: id:num5Button"
    assert calculator.five.invoked == 1


def test_get_elements_filters_by_type(call, calculator):
    text = call("windows_get_elements", locator="type:Button")
    assert "Found 1 elements" in text and "Five" in text


def test_a_missing_element_tells_the_agent_what_to_try_next(call, calculator):
    text = call("windows_click", locator="id:nope")
    assert "Failed to click" in text and "windows_print_tree()" in text
