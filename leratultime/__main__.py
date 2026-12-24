import argparse
import asyncio
from pathlib import Path

from .chrome_acp import ChromeACPBridge, ChromeACPClient
from .opencode_bridge import OpenCodeBridge
from .protocol import load_models


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pont terminal opencode ↔ Chrome ACP")
    parser.add_argument("--models", default="models.json")
    parser.add_argument("--acp-url", default="http://127.0.0.1:9315")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--http-port", type=int, default=8766)
    parser.add_argument("--timeout", type=float, default=180)
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("L’API opencode doit rester liée à 127.0.0.1, localhost ou ::1")
    models = load_models(Path(args.models).read_text(encoding="utf-8"))
    client = ChromeACPClient(args.acp_url)
    bridge = ChromeACPBridge(client=client, models=models, timeout=args.timeout)
    await bridge.start()
    http = OpenCodeBridge(
        bridge=bridge,
        models=models,
        host=args.host,
        port=args.http_port,
        timeout=args.timeout,
    )
    http.start()
    print(f"Chrome ACP MCP: {client.base_url}/mcp")
    print(f"API opencode locale: http://{args.host}:{http.port}/v1")
    print("Extension officielle Chrome ACP requise sur le navigateur")
    try:
        await asyncio.Event().wait()
    finally:
        await asyncio.to_thread(http.stop)
        await bridge.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
