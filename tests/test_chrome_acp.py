import json
import unittest
from unittest.mock import patch

from leratultime.chrome_acp import ChromeACPBridge, ChromeACPClient, ChromeACPError
from leratultime.protocol import ModelConfig


MODEL = ModelConfig(
    id="qwen4-max",
    name="Qwen4-Max via Chrome ACP",
    site="qwen",
    url="https://chat.qwen.ai/",
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def mcp_result(text, is_error=False):
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "content": [{"type": "text", "text": text}],
            "isError": is_error,
        },
    }


class ChromeACPClientTests(unittest.TestCase):
    def test_list_tabs_parses_official_mcp_markdown(self):
        text = (
            "# Browser Tabs\n\nFound 2 open tab(s):\n\n"
            "- **Tab 7** (active): Qwen\n  URL: https://chat.qwen.ai/\n"
            "- **Tab 8**: Autre\n  URL: https://example.com"
        )
        with patch("leratultime.chrome_acp.urllib.request.urlopen", return_value=FakeResponse(mcp_result(text))):
            tabs = ChromeACPClient("http://acp.test").list_tabs()

        self.assertEqual(tabs[0]["id"], 7)
        self.assertEqual(tabs[0]["url"], "https://chat.qwen.ai/")
        self.assertEqual(tabs[1]["id"], 8)

    def test_read_tab_parses_official_mcp_markdown(self):
        text = (
            "# Browser Read Result\n## Page Info\n- Tab ID: 7\n"
            "- URL: https://chat.qwen.ai/\n- Title: Qwen\n"
            "- Viewport: 100x100\n- Scroll Position: (0, 0)\n"
            "## Page Content\nContenu de la page"
        )
        with patch("leratultime.chrome_acp.urllib.request.urlopen", return_value=FakeResponse(mcp_result(text))):
            result = ChromeACPClient("http://acp.test").read_tab(7)

        self.assertEqual(result["url"], "https://chat.qwen.ai/")
        self.assertEqual(result["dom"], "Contenu de la page")

    def test_execute_parses_json_script_result(self):
        text = (
            "# Browser Execute Result\n\n- Tab ID: 7\n- URL: https://chat.qwen.ai/\n\n"
            "## Script Result\n```\n{\"ok\": true}\n```"
        )
        with patch("leratultime.chrome_acp.urllib.request.urlopen", return_value=FakeResponse(mcp_result(text))):
            result = ChromeACPClient("http://acp.test").execute(7, "return { ok: true };")

        self.assertEqual(result, {"ok": True})

    def test_execute_surfaces_page_script_error(self):
        text = "# Browser Execute Result\n\n## Script Error\nChamp introuvable"
        with patch("leratultime.chrome_acp.urllib.request.urlopen", return_value=FakeResponse(mcp_result(text, True))):
            with self.assertRaisesRegex(ChromeACPError, "Champ introuvable"):
                ChromeACPClient("http://acp.test").execute(7, "return null;")

    def test_json_rpc_error_is_actionable(self):
        payload = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "Méthode inconnue"}}
        with patch("leratultime.chrome_acp.urllib.request.urlopen", return_value=FakeResponse(payload)):
            with self.assertRaisesRegex(ChromeACPError, "Méthode inconnue"):
                ChromeACPClient("http://acp.test").call_tool("browser_tabs")


class FakeClient:
    base_url = "http://acp.test"

    def __init__(self):
        self.scripts = []
        self.recaptcha_reads = 0
        self.response_reads = 0

    def list_tabs(self):
        return [{"id": 7, "title": "Qwen", "url": "https://chat.qwen.ai/"}]

    def find_tab(self, url_prefix):
        return self.list_tabs()[0]

    def execute(self, tab_id, script):
        self.scripts.append(script)
        if "leratultime: new-chat" in script:
            return {"ok": True}
        if "leratultime: recaptcha" in script:
            self.recaptcha_reads += 1
            return {"present": self.recaptcha_reads == 1, "solved": self.recaptcha_reads > 1}
        if "leratultime: variant-open" in script:
            return {"ok": True}
        if "leratultime: variant-select" in script:
            return {"ok": True}
        if "leratultime: response" in script:
            self.response_reads += 1
            if self.response_reads == 1:
                return {"texts": ["Ancienne réponse"]}
            return {"texts": ["Ancienne réponse", "Nouvelle réponse"]}
        if "leratultime: set-prompt" in script:
            return {"ok": True}
        if "leratultime: send-prompt" in script:
            return {"ok": True}
        raise AssertionError("Script inattendu")


class ChromeACPBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_completion_uses_official_browser_tools_and_reports_status(self):
        client = FakeClient()
        bridge = ChromeACPBridge(
            client=client,
            models=[MODEL],
            poll_interval=0.01,
            stable_seconds=0.02,
            response_timeout=1,
            recaptcha_timeout=1,
        )
        await bridge.start()
        statuses = []

        result = await bridge.request_completion(
            model=MODEL,
            variant="reflection",
            messages=[{"role": "user", "content": "Bonjour"}],
            on_status=lambda status, message: statuses.append((status, message)),
        )

        self.assertEqual(result["content"], "Nouvelle réponse")
        self.assertEqual(result["model"], "qwen4-max")
        self.assertIn("reCAPTCHA détecté, cliquez manuellement", [message for _, message in statuses])
        self.assertIn("waiting_response", [status for status, _ in statuses])
        self.assertTrue(
            any(
                "leratultime: set-prompt" in script and "Bonjour" in script and "[user]" in script
                for script in client.scripts
            )
        )

    async def test_missing_qwen_tab_explains_manual_step(self):
        class EmptyClient(FakeClient):
            def find_tab(self, url_prefix):
                raise ChromeACPError("Ouvrez https://chat.qwen.ai/ dans Chrome")

        bridge = ChromeACPBridge(client=EmptyClient(), models=[MODEL])
        await bridge.start()

        with self.assertRaisesRegex(ChromeACPError, "Ouvrez https://chat.qwen.ai/"):
            await bridge.request_completion(
                model=MODEL,
                variant="auto",
                messages=[{"role": "user", "content": "Bonjour"}],
            )


if __name__ == "__main__":
    unittest.main()
