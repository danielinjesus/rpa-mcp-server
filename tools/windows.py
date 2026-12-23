"""Windows UI automation tools using pywinauto directly."""

import logging
import os
import time

logger = logging.getLogger(__name__)

# Module-level state persists across tool calls
_desktop = None
_active_window = None
_apps = {}  # pid -> Application


def _get_desktop():
    global _desktop
    if _desktop is None:
        from pywinauto import Desktop
        _desktop = Desktop(backend="uia")
    return _desktop


def _parse_locator(segment: str) -> dict:
    """Parse one locator segment into pywinauto kwargs."""
    segment = segment.strip()
    prefixes = [
        ("name:", "title"),
        ("id:", "auto_id"),
        ("automationid:", "auto_id"),
        ("class:", "class_name"),
        ("type:", "control_type"),
        ("control:", "control_type"),
        ("regex:", "title_re"),
    ]
    lower = segment.lower()
    for prefix, kwarg in prefixes:
        if lower.startswith(prefix):
            return {kwarg: segment[len(prefix):]}
    # Default: treat as window title
    return {"title": segment}


def _find_element(locator: str, from_desktop: bool = False):
    """Find a UI element by locator string.

    Single locator (e.g. "id:num5Button") searches within the active window.
    Chained locator with > (e.g. "name:Calculator > id:num5Button") starts from desktop.
    """
    parts = [p.strip() for p in locator.split(">")]

    if len(parts) > 1 or from_desktop or _active_window is None:
        kwargs = _parse_locator(parts[0])
        spec = _get_desktop().window(**kwargs)
        rest = parts[1:]
    else:
        kwargs = _parse_locator(parts[0])
        # _active_window is a resolved wrapper, which cannot search; go back to a spec by handle
        spec = _get_desktop().window(handle=_active_window.handle).child_window(**kwargs)
        rest = []

    for part in rest:
        kwargs = _parse_locator(part)
        spec = spec.child_window(**kwargs)

    return spec


def _element_info(el) -> str:
    """Format element info as a readable string."""
    info = el.element_info
    lines = [
        f"Name: {info.name}",
        f"Control Type: {info.control_type}",
        f"Automation ID: {info.automation_id}",
        f"Class: {info.class_name}",
        f"Enabled: {info.enabled}",
    ]
    rect = info.rectangle
    if rect:
        lines.append(f"Rect: ({rect.left}, {rect.top}, {rect.right}, {rect.bottom})")
    try:
        lines.append(f"Children: {len(el.children())}")
    except Exception:
        pass
    return "\n".join(lines)


def _build_tree(el, depth: int = 0, max_depth: int = 3) -> list[str]:
    """Recursively build a UI element tree as formatted lines."""
    lines = []
    indent = "  " * depth
    try:
        info = el.element_info
        text = f"{indent}{info.control_type}"
        if info.name:
            text += f" '{info.name}'"
        if info.automation_id:
            text += f" (id: {info.automation_id})"
        if info.class_name:
            text += f" [{info.class_name}]"
        lines.append(text)

        if depth < max_depth:
            for child in el.children():
                lines.extend(_build_tree(child, depth + 1, max_depth))
    except Exception as e:
        lines.append(f"{indent}[Error: {e}]")
    return lines


# ---------------------------------------------------------------------------
# Tool registration
# ---------------------------------------------------------------------------

def register(mcp):
    """Register all windows_* tools on the FastMCP instance."""

    @mcp.tool()
    def windows_run(command: str) -> str:
        """Launch a Windows application.

        Args:
            command: Program path (e.g. "calc.exe", "notepad.exe", "C:\\Program Files\\...\\app.exe")
        """
        global _active_window
        try:
            from pywinauto.application import Application
            app = Application(backend="uia").start(command)
            pid = app.process
            _apps[pid] = app
            time.sleep(1)
            _active_window = app.top_window().wrapper_object()
            title = _active_window.window_text()
            return f"Launched '{command}' (PID: {pid}, window: '{title}'). Use windows_print_tree() to inspect UI elements."
        except Exception as e:
            return f"Failed to launch '{command}': {e}"

    @mcp.tool()
    def windows_control(locator: str) -> str:
        """Focus and activate a window. Sets it as the active window for subsequent commands.

        Args:
            locator: Window locator (e.g. "name:Calculator", "regex:Calc.*", "class:Notepad")
        """
        global _active_window
        try:
            wrapper = _find_element(locator, from_desktop=True).wrapper_object()
            wrapper.set_focus()
            _active_window = wrapper
            return f"Focused window: '{wrapper.window_text()}'"
        except Exception as e:
            return f"Window '{locator}' not found: {e}. Use windows_list_windows() to see available windows."

    @mcp.tool()
    def windows_click(locator: str) -> str:
        """Click a UI element.

        Args:
            locator: Element locator (e.g. "id:num5Button", "name:Five", "name:Calculator > type:Button > name:Five")
        """
        try:
            wrapper = _find_element(locator).wrapper_object()
            # Try UIA Invoke pattern first
            try:
                wrapper.iface_invoke.Invoke()
                return f"Invoked: {locator}"
            except Exception:
                pass
            # Fallback to physical click
            wrapper.click_input()
            return f"Clicked: {locator}"
        except Exception as e:
            return f"Failed to click '{locator}': {e}. Use windows_print_tree() to inspect available elements."

    @mcp.tool()
    def windows_type(locator: str, text: str) -> str:
        """Type text into a UI element (input field, text box, etc.).

        Args:
            locator: Element locator (e.g. "id:searchBox", "type:Edit")
            text: Text to type
        """
        try:
            _find_element(locator).type_keys(text, with_spaces=True)
            return f"Typed into {locator}"
        except Exception as e:
            return f"Failed to type into '{locator}': {e}. Use windows_print_tree() to find input elements."

    @mcp.tool()
    def windows_send_keys(keys: str) -> str:
        """Send keyboard input to the active window. Uses pywinauto key syntax.

        Args:
            keys: Key sequence (e.g. "{ENTER}", "{VK_CONTROL}a", "{VK_CONTROL}c", "96+4=", "{VK_MENU}{F4}")
        """
        try:
            from pywinauto import keyboard
            keyboard.send_keys(keys)
            return f"Sent keys: {keys}"
        except Exception as e:
            return f"Failed to send keys: {e}"

    @mcp.tool()
    def windows_get_element(locator: str) -> str:
        """Get detailed info about a UI element.

        Args:
            locator: Element locator (e.g. "id:CalculatorResults", "name:Calculator > id:result")
        """
        try:
            wrapper = _find_element(locator).wrapper_object()
            return _element_info(wrapper)
        except Exception as e:
            return f"Element '{locator}' not found: {e}. Use windows_print_tree() to inspect available elements."

    @mcp.tool()
    def windows_get_elements(locator: str) -> str:
        """Find all matching UI elements in the active window.

        Args:
            locator: Filter criteria (e.g. "type:Button", "class:Edit", "name:OK")
        """
        try:
            kwargs = _parse_locator(locator)
            source = _active_window if _active_window else _get_desktop()
            elements = source.descendants(**kwargs)

            if not elements:
                return f"No elements matching '{locator}'. Use windows_print_tree() to inspect the UI tree."

            lines = [f"Found {len(elements)} elements:"]
            for i, el in enumerate(elements[:30]):
                info = el.element_info
                entry = f"  [{i}] {info.control_type} '{info.name}'"
                if info.automation_id:
                    entry += f" (id: {info.automation_id})"
                lines.append(entry)
            if len(elements) > 30:
                lines.append(f"  ... and {len(elements) - 30} more")
            return "\n".join(lines)
        except Exception as e:
            return f"Failed to find elements: {e}"

    @mcp.tool()
    def windows_get_value(locator: str, attribute: str = "Name") -> str:
        """Read a property from a UI element.

        Args:
            locator: Element locator
            attribute: Property name — Name, Value, AutomationId, ClassName, ControlType, Enabled, Visible
        """
        try:
            wrapper = _find_element(locator).wrapper_object()
            info = wrapper.element_info
            key = attribute.lower().replace("_", "")
            lookup = {
                "name": lambda: info.name,
                "automationid": lambda: info.automation_id,
                "classname": lambda: info.class_name,
                "controltype": lambda: info.control_type,
                "enabled": lambda: str(info.enabled),
                "visible": lambda: str(info.visible),
            }
            if key in lookup:
                return str(lookup[key]())
            # "value" or "text" — try multiple approaches
            if key in ("value", "text"):
                try:
                    return wrapper.iface_value.CurrentValue
                except Exception:
                    return wrapper.window_text() or info.name
            return wrapper.window_text() or info.name
        except Exception as e:
            return f"Failed to get '{attribute}' from '{locator}': {e}"

    @mcp.tool()
    def windows_set_value(locator: str, value: str) -> str:
        """Set the value of a UI element.

        Args:
            locator: Element locator
            value: Value to set
        """
        try:
            wrapper = _find_element(locator).wrapper_object()
            # Try set_edit_text first (Edit controls)
            try:
                wrapper.set_edit_text(value)
                return f"Set value on {locator}"
            except Exception:
                pass
            # Try UIA ValuePattern
            try:
                wrapper.iface_value.SetValue(value)
                return f"Set value on {locator}"
            except Exception:
                pass
            # Fallback: select all, delete, type
            wrapper.type_keys("^a{DELETE}", with_spaces=False)
            wrapper.type_keys(value, with_spaces=True)
            return f"Typed value into {locator}"
        except Exception as e:
            return f"Failed to set value on '{locator}': {e}. Use windows_print_tree() to verify the element."

    @mcp.tool()
    def windows_print_tree(locator: str = "", depth: int = 3) -> str:
        """Dump the UI element tree. Essential for discovering element locators.

        Args:
            locator: Window/element locator. Empty = use active window (or list top-level windows).
            depth: How deep to traverse (default 3).
        """
        try:
            if locator:
                root = _find_element(locator, from_desktop=True).wrapper_object()
            elif _active_window:
                root = _active_window
            else:
                # No active window — list top-level windows
                windows = _get_desktop().windows()
                lines = ["No active window. Top-level windows:"]
                for w in windows[:25]:
                    info = w.element_info
                    if info.name:
                        lines.append(f"  '{info.name}' [{info.class_name}]")
                lines.append("\nUse windows_control('name:WindowTitle') to focus a window first.")
                return "\n".join(lines)

            tree_lines = _build_tree(root, depth=0, max_depth=depth)
            if len(tree_lines) > 500:
                tree_lines = tree_lines[:500]
                tree_lines.append("  ... truncated (use smaller depth or specific locator)")
            return "\n".join(tree_lines)
        except Exception as e:
            return f"Failed to print tree: {e}"

    @mcp.tool()
    def windows_screenshot(locator: str = "", filename: str = "") -> str:
        """Capture a screenshot of a window or element.

        Args:
            locator: Element locator. Empty = active window.
            filename: Output file path. Empty = auto-generated in temp directory.
        """
        try:
            if locator:
                el = _find_element(locator).wrapper_object()
            elif _active_window:
                el = _active_window
            else:
                return "No active window. Use windows_control() to focus a window first."

            image = el.capture_as_image()
            if not filename:
                import tempfile
                filename = os.path.join(
                    tempfile.gettempdir(),
                    f"rpa_screenshot_{int(time.time())}.png",
                )
            image.save(filename)
            return f"Screenshot saved: {filename}"
        except Exception as e:
            return f"Failed to capture screenshot: {e}"

    @mcp.tool()
    def windows_close(locator: str = "") -> str:
        """Close a window.

        Args:
            locator: Window locator. Empty = close active window.
        """
        global _active_window
        try:
            if locator:
                el = _find_element(locator, from_desktop=True).wrapper_object()
            elif _active_window:
                el = _active_window
            else:
                return "No active window to close."

            title = el.window_text()
            el.close()
            if not locator or el == _active_window:
                _active_window = None
            return f"Closed: '{title}'"
        except Exception as e:
            return f"Failed to close window: {e}"

    @mcp.tool()
    def windows_list_windows() -> str:
        """List all visible top-level windows. Useful for discovering window names."""
        try:
            windows = _get_desktop().windows()
            visible = [w for w in windows if w.is_visible() and w.window_text()]
            if not visible:
                return "No visible windows found."
            lines = [f"Visible windows ({len(visible)}):"]
            for w in visible:
                info = w.element_info
                pid_str = ""
                try:
                    pid_str = f" PID:{info.process_id}"
                except Exception:
                    pass
                lines.append(f"  '{info.name}' [{info.class_name}]{pid_str}")
            return "\n".join(lines)
        except Exception as e:
            return f"Failed to list windows: {e}"
