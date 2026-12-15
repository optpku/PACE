"""Private per-call stdio MCP bridge to the same host tools used by Responses."""

import json
import socket
import socketserver
import sys
import tempfile
import threading
from contextlib import contextmanager
from contextvars import copy_context
from pathlib import Path


@contextmanager
def bridge(view, specs):
    """Expose exactly the selected tool allowlist. Keep model clients inside the host."""
    catalog = {s["function"]["name"]: s["function"] for s in specs}

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(10)
            try:
                request = json.loads(self.rfile.readline(1_000_000))
                if request["method"] == "tools/list":
                    response = {"tools": [
                        {"name": key, "description": spec["description"], "inputSchema": spec["parameters"]}
                        for key, spec in catalog.items()
                    ]}
                else:
                    params = request["params"]
                    if request["method"] != "tools/call" or params["name"] not in catalog:
                        raise ValueError("tool unavailable in this role")
                    value = view.execute(params["name"], params.get("arguments", {}), operation_id=str(request["id"]))
                    response = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}]}
            except Exception as exc:
                response = {"isError": True, "content": [{"type": "text", "text": str(exc)[:800]}]}
            try:
                self.wfile.write(json.dumps(response).encode() + b"\n")
            except BrokenPipeError:
                pass  # The host retains any completed review even on client disconnect.

    with tempfile.TemporaryDirectory(prefix="pace-rpc-", dir="/tmp") as directory:
        address = str(Path(directory) / "host.sock")
        with socketserver.UnixStreamServer(address, Handler) as server:
            ctx = copy_context()
            worker = threading.Thread(target=ctx.run, args=(server.serve_forever, .05), daemon=True)
            worker.start()
            try:
                args = ["-I", "-S", str(Path(__file__).resolve()), address]
                yield ["-c", "mcp_servers.pace_math.command=" + json.dumps(sys.executable),
                       "-c", "mcp_servers.pace_math.args=" + json.dumps(args, ensure_ascii=False),
                       "-c", "mcp_servers.pace_math.tool_timeout_sec=3600"]
            finally:
                server.shutdown()
                worker.join()


def stdio(address):
    for line in sys.stdin:
        item = json.loads(line)
        if "id" not in item:
            continue
        reply = {"jsonrpc": "2.0", "id": item["id"]}
        method = item.get("method")
        if method == "initialize":
            reply["result"] = {"protocolVersion": item["params"]["protocolVersion"],
                               "capabilities": {"tools": {}},
                               "serverInfo": {"name": "pace_math", "version": "1"}}
        elif method == "ping":
            reply["result"] = {}
        elif method in ("tools/list", "tools/call"):
            with socket.socket(socket.AF_UNIX) as channel:
                channel.connect(address)
                channel.sendall(line.encode())
                with channel.makefile("rb") as stream:
                    reply["result"] = json.loads(stream.readline())
        else:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    stdio(sys.argv[1])
