import argparse
import asyncio
import os
from pathlib import Path

from .opencode_bridge import OpenCodeBridge
from .protocol import load_models
from .server import BridgeServer


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="LeRatUltime local bridge")
    parser.add_argument("--models", default="models.json")
    parser.add_argument("--token-env", default="LERATULTIME_TOKEN")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--ws-port", type=int, default=8765)
    parser.add_argument("--http-port", type=int, default=8766)
    parser.add_argument("--timeout", type=float, default=180)
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    token = os.environ.get(args.token_env, "")
    if not token:
        raise SystemExit(f"La variable {args.token_env} doit contenir un jeton local")
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Le serveur doit rester lié à 127.0.0.1, localhost ou ::1")
    models = load_models(Path(args.models).read_text(encoding="utf-8"))
    bridge = BridgeServer(token=token, models=models, host=args.host, port=args.ws_port)
    await bridge.start()
    http = OpenCodeBridge(
        bridge=bridge,
        models=models,
        token=token,
        host=args.host,
        port=args.http_port,
        timeout=args.timeout,
    )
    http.start()
    print(f"WebSocket local: ws://{args.host}:{bridge.port}")
    print(f"API OpenCode locale: http://{args.host}:{http.port}/v1")
    print("Extension Chrome attendue sur cette connexion")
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
