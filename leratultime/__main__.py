import argparse
import asyncio
import os
from importlib import resources
from pathlib import Path

from .network import detect_local_ipv4, interface_ipv4, is_allowed_ws_host
from .opencode_bridge import OpenCodeBridge
from .protocol import load_models
from .server import BridgeServer


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="LeRatUltime local bridge")
    parser.add_argument("--models", help="Chemin vers un catalogue JSON personnalisé")
    parser.add_argument("--token-env", default="LERATULTIME_TOKEN")
    parser.add_argument("--host", default="127.0.0.1", help="Hôte HTTP local pour opencode")
    ws_group = parser.add_mutually_exclusive_group()
    ws_group.add_argument("--ws-host", help="Hôte WebSocket local ou IP locale précise")
    ws_group.add_argument("--interface", help="Interface réseau pour détecter l’IP WebSocket, ex. arc0")
    ws_group.add_argument("--auto-interface", action="store_true", help="Détecte automatiquement une IP locale privée")
    parser.add_argument("--ws-port", type=int, default=8765)
    parser.add_argument("--http-port", type=int, default=8766)
    parser.add_argument("--timeout", type=float, default=180)
    return parser.parse_args()


def url_host(host: str) -> str:
    if ":" in host and not host.startswith("["):
        return f"[{host}]"
    return host


async def main() -> None:
    args = parse_args()
    token = os.environ.get(args.token_env, "")
    if not token:
        raise SystemExit(f"La variable {args.token_env} doit contenir un jeton local")
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("L’API opencode doit rester liée à 127.0.0.1, localhost ou ::1")
    ws_host = args.ws_host or args.host
    if args.auto_interface or args.interface:
        try:
            ws_host = detect_local_ipv4() if args.auto_interface else interface_ipv4(args.interface)
        except (ValueError, RuntimeError) as error:
            raise SystemExit(str(error)) from error
    if not is_allowed_ws_host(ws_host):
        raise SystemExit("Hôte WebSocket non autorisé : utilise localhost ou une IP locale privée")
    if args.models:
        models_source = Path(args.models).read_text(encoding="utf-8")
    else:
        models_source = resources.files("leratultime").joinpath("models.json").read_text(encoding="utf-8")
    models = load_models(models_source)
    bridge = BridgeServer(token=token, models=models, host=ws_host, port=args.ws_port)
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
    print(f"WebSocket local: ws://{url_host(ws_host)}:{bridge.port}")
    print(f"API OpenCode locale: http://{url_host(args.host)}:{http.port}/v1")
    print("Extension Chrome attendue sur cette connexion")
    try:
        await asyncio.Event().wait()
    finally:
        await asyncio.to_thread(http.stop)
        await bridge.stop()


def cli() -> None:
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    cli()
