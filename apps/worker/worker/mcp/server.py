from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    read_only: bool
    handler: Callable[[dict[str, Any]], dict[str, Any]]


class MCPToolServer:
    """Minimal in-process MCP-style tool registry (read-only enforcement).

    Real deployment exposes these as authenticated MCP servers; this skeleton
    validates contracts and permission boundaries.
    """

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {"name": t.name, "description": t.description, "read_only": t.read_only}
            for t in self._tools.values()
        ]

    def call(self, name: str, payload: dict[str, Any], *, allow_write: bool = False) -> dict[str, Any]:
        tool = self._tools.get(name)
        if not tool:
            raise KeyError(name)
        if (not tool.read_only) and (not allow_write):
            raise PermissionError("write tool requires explicit approval/allow_write")
        return tool.handler(payload)
