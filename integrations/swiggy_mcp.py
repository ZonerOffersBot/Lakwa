"""Official Swiggy Builders Club MCP transport.

This module is intentionally stateless: callers must provide the authenticated
end-user access token for each request. Never put a user's Swiggy token in a
global environment variable or expose it to the Mini App JavaScript.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

import requests

FOOD_MCP_URL = "https://mcp.swiggy.com/food"
DEFAULT_TIMEOUT = 25


class SwiggyMCPError(RuntimeError):
    """Raised when Swiggy MCP returns an HTTP or JSON-RPC error."""


class SwiggyMCPClient:
    def __init__(self, endpoint: str = FOOD_MCP_URL, timeout: int = DEFAULT_TIMEOUT):
        self.endpoint = endpoint
        self.timeout = timeout

    def call_tool(
        self,
        access_token: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Call one Swiggy Food MCP tool for the supplied user's token."""
        if not access_token or not access_token.strip():
            raise SwiggyMCPError("A user-authorized Swiggy access token is required.")
        if not tool_name or not tool_name.strip():
            raise ValueError("tool_name is required")

        request_id = str(uuid.uuid4())
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments or {},
            },
        }
        try:
            response = requests.post(
                self.endpoint,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                },
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise SwiggyMCPError(f"Swiggy MCP request failed: {exc}") from exc

        result = self._decode_response(response)
        if result.get("error"):
            error = result["error"]
            message = error.get("message", "Unknown JSON-RPC error") if isinstance(error, dict) else str(error)
            raise SwiggyMCPError(message)

        tool_result = result.get("result")
        if not isinstance(tool_result, dict):
            raise SwiggyMCPError("Swiggy MCP returned an unexpected response.")
        if tool_result.get("isError"):
            blocks = tool_result.get("content") or []
            message = "Swiggy tool call failed."
            if blocks and isinstance(blocks[0], dict):
                message = blocks[0].get("text") or message
            raise SwiggyMCPError(message)
        return tool_result

    @staticmethod
    def _decode_response(response: requests.Response) -> dict[str, Any]:
        """Decode either JSON or the streamable-HTTP SSE response format."""
        content_type = response.headers.get("content-type", "").lower()
        if "text/event-stream" not in content_type:
            try:
                body = response.json()
            except ValueError as exc:
                raise SwiggyMCPError("Swiggy MCP returned invalid JSON.") from exc
            if not isinstance(body, dict):
                raise SwiggyMCPError("Swiggy MCP returned a non-object response.")
            return body

        # MCP streamable HTTP may return the JSON-RPC message in an SSE data event.
        for line in response.text.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                if not raw or raw == "[DONE]":
                    continue
                try:
                    body = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if isinstance(body, dict) and ("result" in body or "error" in body):
                    return body
        raise SwiggyMCPError("No JSON-RPC result was found in Swiggy's event stream.")
