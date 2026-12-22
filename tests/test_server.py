import asyncio
import json
import unittest

from websockets.asyncio.client import connect

from leratultime.protocol import ModelConfig
from leratultime.server import BridgeServer


TOKEN = "test-token"
MODEL = ModelConfig(
    id="qwen4-max",
    name="Qwen4-Max",
    site="qwen",
    url="https://chat.qwen.ai/",
)


class BridgeServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.server = BridgeServer(token=TOKEN, models=[MODEL], host="127.0.0.1", port=0)
        await self.server.start()
        self.uri = f"ws://127.0.0.1:{self.server.port}"

    async def asyncTearDown(self):
        await self.server.stop()

    async def connect_extension(self):
        return await connect(
            self.uri,
            origin="chrome-extension://test-extension",
            subprotocols=[f"leratultime.{TOKEN}"],
        )

    async def test_routes_chat_request_and_response(self):
        extension = await self.connect_extension()
        try:
            request_task = asyncio.create_task(
                self.server.request_completion(
                    model=MODEL,
                    variant="rapid",
                    messages=[{"role": "user", "content": "Bonjour"}],
                )
            )
            message = json.loads(await asyncio.wait_for(extension.recv(), timeout=2))
            self.assertEqual(message["type"], "chat_request")
            self.assertEqual(message["variant"], "rapid")
            self.assertIn("Bonjour", message["prompt"])

            await extension.send(
                json.dumps(
                    {
                        "type": "status",
                        "requestId": message["requestId"],
                        "status": "waiting_response",
                    }
                )
            )
            await extension.send(
                json.dumps(
                    {
                        "type": "chat_response",
                        "requestId": message["requestId"],
                        "ok": True,
                        "content": "Réponse complète",
                    }
                )
            )

            response = await asyncio.wait_for(request_task, timeout=2)
            self.assertEqual(response["content"], "Réponse complète")
            self.assertEqual(response["model"], "qwen4-max")
        finally:
            await extension.close()

    async def test_rejects_wrong_token(self):
        with self.assertRaises(Exception):
            await connect(
                self.uri,
                origin="chrome-extension://test-extension",
                subprotocols=["leratultime.wrong-token"],
            )

    async def test_rejects_non_extension_origin(self):
        with self.assertRaises(Exception):
            await connect(
                self.uri,
                origin="https://example.com",
                subprotocols=[f"leratultime.{TOKEN}"],
            )

    async def test_returns_error_when_extension_disconnects(self):
        extension = await self.connect_extension()
        request_task = asyncio.create_task(
            self.server.request_completion(
                model=MODEL,
                variant="auto",
                messages=[{"role": "user", "content": "Bonjour"}],
            )
        )
        message = json.loads(await asyncio.wait_for(extension.recv(), timeout=2))
        await extension.close()

        with self.assertRaisesRegex(RuntimeError, "déconnectée"):
            await asyncio.wait_for(request_task, timeout=2)
        self.assertIsNotNone(message["requestId"])


if __name__ == "__main__":
    unittest.main()
