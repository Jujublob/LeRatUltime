import asyncio
import json
import queue
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .chrome_acp import ChromeACPBridge
from .protocol import ModelConfig, OpenCodeRequest, parse_opencode_request


class OpenCodeBridge:
    def __init__(
        self,
        *,
        bridge: ChromeACPBridge,
        models: list[ModelConfig],
        host: str = "127.0.0.1",
        port: int = 8766,
        timeout: float = 180,
    ) -> None:
        self.bridge = bridge
        self.models = {model.id: model for model in models}
        self.host = host
        self.port = port
        self.timeout = timeout
        self._server: ThreadingHTTPServer | None = None
        self._thread = None

    def start(self) -> None:
        bridge = self
        acp = self.bridge

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/health":
                    connected = acp.check_connection()
                    self._send_json(
                        200,
                        {
                            "status": "ok",
                            "extension_connected": connected,
                            "last_status": acp.last_status,
                            "acp_url": acp.client.base_url,
                        },
                    )
                    return
                if self.path == "/v1/models":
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
                                    "owned_by": "chrome_acp",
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
                try:
                    payload = self._read_payload()
                    request = parse_opencode_request(payload)
                    model = bridge.models.get(request.model)
                    if model is None:
                        self._send_error(404, f"Modèle inconnu: {request.model}")
                        return
                    loop = acp._loop
                    if loop is None:
                        raise RuntimeError("Le pont Chrome ACP n’est pas démarré")
                    if payload.get("stream") is True:
                        self._stream_completion(model, request, loop)
                        return
                    future = asyncio.run_coroutine_threadsafe(
                        acp.request_completion(
                            model=model,
                            variant=request.variant,
                            messages=request.messages,
                        ),
                        loop,
                    )
                    result = future.result(timeout=bridge.timeout)
                    self._send_completion(model, result)
                except ValueError as error:
                    self._send_error(400, str(error))
                except TimeoutError:
                    self._send_error(504, "Délai Chrome ACP dépassé")
                except Exception as error:
                    self._send_error(502, str(error))

            def _read_payload(self) -> dict[str, Any]:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 2_000_000:
                    raise ValueError("Corps de requête invalide")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("La requête doit être un objet JSON")
                return payload

            def _stream_completion(
                self,
                model: ModelConfig,
                request: OpenCodeRequest,
                loop: asyncio.AbstractEventLoop,
            ) -> None:
                statuses: queue.Queue[tuple[str, str]] = queue.Queue()

                def on_status(status: str, message: str) -> None:
                    statuses.put((status, message))

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                completion_id = f"chatcmpl-{uuid.uuid4().hex}"
                created = int(time.time())

                def write_chunk(content: str, finish_reason: str | None = None) -> None:
                    chunk = {
                        "id": completion_id,
                        "object": "chat.completion.chunk",
                        "created": created,
                        "model": model.id,
                        "choices": [
                            {
                                "index": 0,
                                "delta": {"role": "assistant", "content": content},
                                "finish_reason": finish_reason,
                            }
                        ],
                    }
                    self.wfile.write(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode())

                try:
                    future = asyncio.run_coroutine_threadsafe(
                        acp.request_completion(
                            model=model,
                            variant=request.variant,
                            messages=request.messages,
                            on_status=on_status,
                        ),
                        loop,
                    )
                    deadline = time.monotonic() + bridge.timeout
                    while True:
                        try:
                            status, message = statuses.get(timeout=0.1)
                            write_chunk(f"[{status}] {message}")
                            continue
                        except queue.Empty:
                            pass
                        if future.done():
                            while True:
                                try:
                                    status, message = statuses.get_nowait()
                                    write_chunk(f"[{status}] {message}")
                                except queue.Empty:
                                    break
                            break
                        if time.monotonic() >= deadline:
                            future.cancel()
                            raise TimeoutError("Délai Chrome ACP dépassé")
                    result = future.result()
                    write_chunk(result["content"], "stop")
                except Exception as error:
                    write_chunk(f"Erreur : {error}")
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
                self.close_connection = True

            def _send_completion(self, model: ModelConfig, result: dict[str, Any]) -> None:
                self._send_json(
                    200,
                    {
                        "id": f"chatcmpl-{uuid.uuid4().hex}",
                        "object": "chat.completion",
                        "created": int(time.time()),
                        "model": model.id,
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": result["content"]},
                                "finish_reason": "stop",
                            }
                        ],
                    },
                )

            def _send_error(self, status: int, message: str) -> None:
                self._send_json(
                    status,
                    {"error": {"message": message, "type": "chrome_acp_error"}},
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
