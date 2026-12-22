import asyncio
import hmac
import json
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .protocol import ModelConfig, parse_opencode_request
from .server import BridgeServer


class OpenCodeBridge:
    def __init__(
        self,
        *,
        bridge: BridgeServer,
        models: list[ModelConfig],
        token: str,
        host: str = "127.0.0.1",
        port: int = 8766,
        timeout: float = 180,
    ) -> None:
        self.bridge = bridge
        self.models = {model.id: model for model in models}
        self.token = token
        self.host = host
        self.port = port
        self.timeout = timeout
        self._server: ThreadingHTTPServer | None = None
        self._thread = None

    def start(self) -> None:
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/health":
                    self._send_json(
                        200,
                        {
                            "status": "ok",
                            "extension_connected": bridge.bridge._extension is not None,
                            "last_status": bridge.bridge.last_status,
                        },
                    )
                    return
                if self.path == "/v1/models":
                    if not self._authenticated():
                        return
                    self._send_json(
                        200,
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": model.id,
                                    "name": model.name,
                                    "object": "model",
                                    "created": int(time.time()),
                                    "owned_by": "leratultime",
                                }
                                for model in bridge.models.values()
                            ],
                        },
                    )
                    return
                self._send_error(404, "Endpoint introuvable")

            def do_POST(self):
                if self.path != "/v1/chat/completions":
                    self._send_error(404, "Endpoint introuvable")
                    return
                if not self._authenticated():
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length <= 0 or length > 2_000_000:
                        raise ValueError("Corps de requête invalide")
                    payload = json.loads(self.rfile.read(length))
                    if not isinstance(payload, dict):
                        raise ValueError("La requête doit être un objet JSON")
                    request = parse_opencode_request(payload)
                    model = bridge.models.get(request.model)
                    if model is None:
                        self._send_error(404, f"Modèle inconnu: {request.model}")
                        return
                    loop = bridge.bridge._loop
                    if loop is None:
                        raise RuntimeError("Serveur WebSocket non démarré")
                    future = asyncio.run_coroutine_threadsafe(
                        bridge.bridge.request_completion(
                            model=model,
                            variant=request.variant,
                            messages=request.messages,
                        ),
                        loop,
                    )
                    result = future.result(timeout=bridge.timeout)
                    self._send_completion(model, result, payload.get("stream") is True)
                except ValueError as error:
                    self._send_error(400, str(error))
                except TimeoutError:
                    self._send_error(504, "Délai extension Chrome dépassé")
                except Exception as error:
                    self._send_error(502, str(error))

            def _authenticated(self) -> bool:
                authorization = self.headers.get("Authorization", "")
                expected = f"Bearer {bridge.token}"
                if not hmac.compare_digest(authorization, expected):
                    self._send_error(401, "Authentification requise")
                    return False
                return True

            def _send_completion(
                self, model: ModelConfig, result: dict[str, Any], stream: bool
            ) -> None:
                content = result["content"]
                completion_id = f"chatcmpl-{uuid.uuid4().hex}"
                created = int(time.time())
                if stream:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    chunk = {
                        "id": completion_id,
                        "object": "chat.completion.chunk",
                        "created": created,
                        "model": model.id,
                        "choices": [
                            {
                                "index": 0,
                                "delta": {"role": "assistant", "content": content},
                                "finish_reason": None,
                            }
                        ],
                    }
                    self.wfile.write(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode())
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                    self.close_connection = True
                    return
                self._send_json(
                    200,
                    {
                        "id": completion_id,
                        "object": "chat.completion",
                        "created": created,
                        "model": model.id,
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": content},
                                "finish_reason": "stop",
                            }
                        ],
                    },
                )

            def _send_error(self, status: int, message: str) -> None:
                self._send_json(
                    status,
                    {"error": {"message": message, "type": "leratultime_error"}},
                )

            def _send_json(self, status: int, payload: dict[str, Any]) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                return

        self._server = ThreadingHTTPServer((self.host, self.port), Handler)
        self.port = self._server.server_address[1]
        import threading

        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)
