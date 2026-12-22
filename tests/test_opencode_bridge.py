import asyncio
import http.client
import json
import unittest

from websockets.asyncio.client import connect

from leratultime.opencode_bridge import OpenCodeBridge
from leratultime.protocol import ModelConfig
from leratultime.server import BridgeServer


TOKEN = "test-token"
MODEL = ModelConfig(
    id="qwen4-max",
    name="Qwen4-Max",
    site="qwen",
    url="https://chat.qwen.ai/",
)


class OpenCodeBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bridge = BridgeServer(token=TOKEN, models=[MODEL], port=0)
        await self.bridge.start()
        self.http = OpenCodeBridge(
            bridge=self.bridge,
            models=[MODEL],
            token=TOKEN,
            port=0,
            timeout=5,
        )
        self.http.start()
        self.extension = await connect(
            f"ws://127.0.0.1:{self.bridge.port}",
            origin="chrome-extension://test-extension",
            subprotocols=[f"leratultime.{TOKEN}"],
        )

    async def asyncTearDown(self):
        await self.extension.close()
        await asyncio.to_thread(self.http.stop)
        await self.bridge.stop()

    def request(self, method, path, payload=None, authenticated=True):
        connection = http.client.HTTPConnection("127.0.0.1", self.http.port, timeout=5)
        headers = {}
        body = None
        if payload is not None:
            body = json.dumps(payload)
            headers["Content-Type"] = "application/json"
        if authenticated:
            headers["Authorization"] = f"Bearer {TOKEN}"
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        data = response.read()
        result = (response.status, dict(response.getheaders()), data)
        connection.close()
        return result

    async def test_models_endpoint_requires_authentication(self):
        status, _, body = await asyncio.to_thread(
            self.request, "GET", "/v1/models", authenticated=False
        )
        self.assertEqual(status, 401)
        self.assertIn(b"error", body)

    async def test_models_endpoint_returns_catalog(self):
        status, _, body = await asyncio.to_thread(
            self.request, "GET", "/v1/models"
        )
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertEqual(payload["data"][0]["id"], "qwen4-max")
        self.assertEqual(payload["data"][0]["name"], "Qwen4-Max")

    async def test_chat_completion_returns_openai_response(self):
        http_task = asyncio.create_task(
            asyncio.to_thread(
                self.request,
                "POST",
                "/v1/chat/completions",
                {
                    "model": "qwen4-max",
                    "messages": [{"role": "user", "content": "Bonjour"}],
                    "leratultime_variant": "rapid",
                },
            )
        )
        message = json.loads(await asyncio.wait_for(self.extension.recv(), timeout=2))
        await self.extension.send(
            json.dumps(
                {
                    "type": "chat_response",
                    "requestId": message["requestId"],
                    "ok": True,
                    "content": "Réponse du site",
                    "model": "qwen4-max",
                }
            )
        )
        status, _, body = await asyncio.wait_for(http_task, timeout=3)
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertEqual(payload["choices"][0]["message"]["content"], "Réponse du site")
        self.assertEqual(payload["model"], "qwen4-max")

    async def test_chat_completion_supports_sse_streaming(self):
        http_task = asyncio.create_task(
            asyncio.to_thread(
                self.request,
                "POST",
                "/v1/chat/completions",
                {
                    "model": "qwen4-max",
                    "messages": [{"role": "user", "content": "Bonjour"}],
                    "stream": True,
                },
            )
        )
        message = json.loads(await asyncio.wait_for(self.extension.recv(), timeout=2))
        await self.extension.send(
            json.dumps(
                {
                    "type": "chat_response",
                    "requestId": message["requestId"],
                    "ok": True,
                    "content": "Texte complet",
                }
            )
        )
        status, headers, body = await asyncio.wait_for(http_task, timeout=3)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "text/event-stream")
        text = body.decode("utf-8")
        self.assertIn("Texte complet", text)
        self.assertIn("data: [DONE]", text)

    async def test_unknown_model_returns_404(self):
        status, _, body = await asyncio.to_thread(
            self.request,
            "POST",
            "/v1/chat/completions",
            {"model": "inconnu", "messages": [{"role": "user", "content": "Salut"}]},
        )
        self.assertEqual(status, 404)
        self.assertIn(b"error", body)


if __name__ == "__main__":
    unittest.main()
