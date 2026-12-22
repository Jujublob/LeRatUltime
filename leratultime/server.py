import asyncio
import json
import uuid
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.http11 import Headers, Request, Response

from .protocol import ModelConfig, build_chat_request


class BridgeServer:
    def __init__(
        self,
        *,
        token: str,
        models: list[ModelConfig],
        host: str = "127.0.0.1",
        port: int = 8765,
    ) -> None:
        if not token:
            raise ValueError("Un jeton local est obligatoire")
        self.token = token
        self.models = {model.id: model for model in models}
        self.host = host
        self.port = port
        self._server = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._extension: ServerConnection | None = None
        self._pending: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self.last_status: dict[str, Any] | None = None

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._server = await serve(
            self._handle_extension,
            self.host,
            self.port,
            process_request=self._process_request,
            select_subprotocol=self._select_subprotocol,
        )
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        if self._extension is not None:
            await self._extension.close(code=1001, reason="Serveur arrêté")
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
        for future in self._pending.values():
            if not future.done():
                future.set_exception(RuntimeError("Serveur arrêté"))
        self._pending.clear()

    async def request_completion(
        self, *, model: ModelConfig, variant: str, messages: list[dict[str, str]]
    ) -> dict[str, Any]:
        extension = self._extension
        if extension is None:
            raise RuntimeError("Extension Chrome déconnectée")
        request_id = uuid.uuid4().hex
        future = asyncio.get_running_loop().create_future()
        self._pending[request_id] = future
        request = build_chat_request(
            model=model,
            variant=variant,
            messages=messages,
            request_id=request_id,
        )
        try:
            await extension.send(json.dumps(request, ensure_ascii=False))
            return await future
        finally:
            self._pending.pop(request_id, None)

    def _select_subprotocol(
        self, connection: ServerConnection, subprotocols: list[str]
    ) -> str | None:
        expected = f"leratultime.{self.token}"
        return expected if expected in subprotocols else None

    def _process_request(
        self, connection: ServerConnection, request: Request
    ) -> Response | None:
        origin = request.headers.get("Origin", "")
        if not origin.startswith("chrome-extension://"):
            return self._reject(403, "Origine Chrome non autorisée")
        expected = f"leratultime.{self.token}"
        protocols = request.headers.get("Sec-WebSocket-Protocol", "")
        if expected not in [item.strip() for item in protocols.split(",")]:
            return self._reject(403, "Jeton WebSocket invalide")
        return None

    @staticmethod
    def _reject(status_code: int, message: str) -> Response:
        return Response(
            status_code,
            "Forbidden" if status_code == 403 else "Error",
            Headers({"Content-Type": "text/plain; charset=utf-8"}),
            message.encode("utf-8"),
        )

    async def _handle_extension(self, extension: ServerConnection) -> None:
        if self._extension is not None:
            await extension.close(code=1013, reason="Une extension est déjà connectée")
            return
        self._extension = extension
        try:
            async for raw_message in extension:
                message = json.loads(raw_message)
                await self._handle_message(message)
        finally:
            if self._extension is extension:
                self._extension = None
                for request_id, future in list(self._pending.items()):
                    if not future.done():
                        future.set_exception(RuntimeError("Extension Chrome déconnectée"))
                    self._pending.pop(request_id, None)

    async def _handle_message(self, message: dict[str, Any]) -> None:
        message_type = message.get("type")
        request_id = message.get("requestId")
        if message_type == "status":
            self.last_status = message
            return
        if message_type != "chat_response" or not isinstance(request_id, str):
            return
        future = self._pending.get(request_id)
        if future is None or future.done():
            return
        if message.get("ok") is True and isinstance(message.get("content"), str):
            future.set_result(
                {
                    "content": message["content"],
                    "model": message.get("model", "qwen4-max"),
                }
            )
        else:
            future.set_exception(
                RuntimeError(str(message.get("error", "Erreur extension Chrome")))
            )
