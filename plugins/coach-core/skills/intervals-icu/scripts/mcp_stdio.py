#!/usr/bin/env python3
"""Minimal MCP server over stdio (stdlib only), shared by the plugin's servers.

Newline-delimited JSON-RPC 2.0 on stdin/stdout; logs go to stderr only.
Handles initialize, ping, tools/list and tools/call; notifications get no reply.

Subclass StdioServer, set SERVER, INSTRUCTIONS, TOOLS (MCP tool definitions) and
EXPECTED_ERRORS, and add one method per tool name taking the arguments dict and
returning something JSON-serialisable. Expected errors (and ToolError) become tool
results with isError; anything else is logged and reported, and the server keeps running.
"""
from __future__ import annotations

import json
import sys
import traceback

PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"]


class ToolError(Exception):
    pass


class StdioServer:
    SERVER = {"name": "server", "version": "0"}
    INSTRUCTIONS = ""
    TOOLS: list = []
    EXPECTED_ERRORS: tuple = ()

    def call_tool(self, name, args):
        if name not in {t["name"] for t in self.TOOLS}:
            return {"content": [{"type": "text", "text": f"unknown tool {name}"}], "isError": True}
        try:
            result = getattr(self, name)(args or {})
            return {"content": [{"type": "text", "text": json.dumps(result, indent=1, ensure_ascii=False)}]}
        except (ToolError, *self.EXPECTED_ERRORS) as e:
            return {"content": [{"type": "text", "text": f"error: {e}"}], "isError": True}
        except Exception as e:  # noqa: BLE001 - report, keep the server alive
            traceback.print_exc(file=sys.stderr)
            return {"content": [{"type": "text", "text": f"unexpected error: {e}"}], "isError": True}

    def handle(self, msg):
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
            return error(msg.get("id") if isinstance(msg, dict) else None, -32600, "invalid request")
        mid, method, params = msg.get("id"), msg["method"], msg.get("params") or {}
        if "id" not in msg:  # notification
            return None
        if method == "initialize":
            want = params.get("protocolVersion")
            info = {"protocolVersion": want if want in PROTOCOLS else PROTOCOLS[0],
                    "capabilities": {"tools": {"listChanged": False}}, "serverInfo": self.SERVER}
            if self.INSTRUCTIONS:
                info["instructions"] = self.INSTRUCTIONS
            return result(mid, info)
        if method == "ping":
            return result(mid, {})
        if method == "tools/list":
            return result(mid, {"tools": self.TOOLS})
        if method == "tools/call":
            return result(mid, self.call_tool(params.get("name"), params.get("arguments")))
        return error(mid, -32601, f"method not found: {method}")

    def serve(self, stdin=None, stdout=None):
        stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                reply = error(None, -32700, "parse error")
            else:
                if isinstance(msg, list):
                    reply = [r for r in map(self.handle, msg) if r is not None] or None
                else:
                    reply = self.handle(msg)
            if reply is not None:
                stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
                stdout.flush()


def result(mid, value):
    return {"jsonrpc": "2.0", "id": mid, "result": value}


def error(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}
