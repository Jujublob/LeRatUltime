import asyncio
import http.client
import json
import unittest
from types import SimpleNamespace

from leratultime.opencode_bridge import OpenCodeBridge
from leratultime.protocol import ModelConfig


MODEL = ModelConfig(
    id="qwen4-max",
    name="Qwen4-Max via Chrome ACP",
    site="qwen",
    url="https://chat.qwen.ai/",
)


class FakeBridge:
    def __init__(self):
        self.models = {MODEL.id: MODEL}
        self._loop = None
        self.last_status = None
        self.client = SimpleNamespace(base_url="http://acp.test")

    def check_connection(self):
        return True

    async def request_completion(self, *, model, variant, messages, on_status=None):
        self.last_status = {"type": "status", "status": "typing", "message": "Prompt saisi"}
        if on_status is not None:
            on_status("typing", "Prompt saisi")
        await asyncio.sleep(0)
        return {"content": "Réponse Chrome ACP", "model": model.id}


class OpenCodeBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bridge = FakeBridge()
        self.bridge._loop = asyncio.get_running_loop()
        self.http = OpenCodeBridge(
            bridge=self.bridge,
            models=[MODEL],
            port=0,
            timeout=5,
        )
        self.http.start()

    async def asyncTearDown(self):
        await asyncio.to_thread(self.http.stop)

    def request(self, method, path, payload=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.http.port, timeout=5)
        headers = {}
        body = None
        if payload is not None:
            body = json.dumps(payload)
            headers["Content-Type"] = "application/json"
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        data = response.read()
        result = (response.status, dict(response.getheaders()), data)
        connection.close()
        return result

    async def test_health_reports_official_extension_connection(self):
        status, _, body = await asyncio.to_thread(self.request, "GET", "/health")

        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertTrue(payload["extension_connected"])
        self.assertEqual(payload["acp_url"], "http://acp.test")

    async def test_models_endpoint_returns_catalog_without_local_token(self):
        status, _, body = await asyncio.to_thread(self.request, "GET", "/v1/models")

        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertEqual(payload["data"][0]["id"], "qwen4-max")
        self.assertEqual(payload["data"][0]["owned_by"], "chrome_acp")

    async def test_chat_completion_returns_openai_response(self):
        status, _, body = await asyncio.to_thread(
            self.request,
            "POST",
            "/v1/chat/completions",
            {
                "model": "qwen4-max",
                "messages": [{"role": "user", "content": "Bonjour"}],
                "chrome_acp_variant": "rapid",
            },
        )

        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertEqual(payload["choices"][0]["message"]["content"], "Réponse Chrome ACP")
        self.assertEqual(payload["model"], "qwen4-max")

    async def test_chat_completion_streams_acp_statuses(self):
        status, headers, body = await asyncio.to_thread(
            self.request,
            "POST",
            "/v1/chat/completions",
            {
                "model": "qwen4-max",
                "messages": [{"role": "user", "content": "Bonjour"}],
                "stream": True,
            },
        )

        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "text/event-stream")
        text = body.decode("utf-8")
        self.assertIn("[typing] Prompt saisi", text)
        self.assertIn("Réponse Chrome ACP", text)
        self.assertIn("data: [DONE]", text)

    async def test_unknown_model_returns_404(self):
        status, _, body = await asyncio.to_thread(
            self.request,
            "POST",
            "/v1/chat/completions",
            {"model": "inconnu", "messages": [{"role": "user", "content": "Salut"}]},
        )

        self.assertEqual(status, 404)
        self.assertIn(b"chrome_acp_error", body)


if __name__ == "__main__":
    unittest.main()
