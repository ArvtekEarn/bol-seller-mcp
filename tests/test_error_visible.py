"""MCP SDK 2 hides the text of any exception that is not a ToolError ("Error executing tool x").
Our errors carry the fix for the user (wrong key, wrong URL), so they must be ToolErrors."""
from bol_mcp.client import BolError


def test_error_is_tool_error():
    names = [c.__name__ for c in BolError.__mro__]
    assert "ToolError" in names
    assert str(BolError("wrong key")) == "wrong key"
