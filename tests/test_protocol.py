import unittest

from leratultime.protocol import (
    ModelConfig,
    build_chat_request,
    build_prompt,
    load_models,
    parse_opencode_request,
)


class ProtocolTests(unittest.TestCase):
    def test_build_prompt_preserves_system_and_user_messages(self):
        messages = [
            {"role": "system", "content": "Tu es précis."},
            {"role": "user", "content": "Bonjour\nÀ demain"},
        ]

        self.assertEqual(
            build_prompt(messages),
            "[system]\nTu es précis.\n[/system]\n\n[user]\nBonjour\nÀ demain\n[/user]",
        )

    def test_parse_opencode_request_reads_variant_and_messages(self):
        request = parse_opencode_request(
            {
                "model": "qwen4-max",
                "messages": [{"role": "user", "content": "Salut"}],
                "leratultime_variant": "reflection",
            }
        )

        self.assertEqual(request.model, "qwen4-max")
        self.assertEqual(request.variant, "reflection")
        self.assertEqual(request.messages[0]["content"], "Salut")

    def test_parse_opencode_request_rejects_empty_messages(self):
        with self.assertRaisesRegex(ValueError, "messages"):
            parse_opencode_request({"model": "qwen4-max", "messages": []})

    def test_build_chat_request_contains_site_and_prompt(self):
        model = ModelConfig(
            id="qwen4-max",
            name="Qwen4-Max",
            site="qwen",
            url="https://chat.qwen.ai/",
        )
        request = build_chat_request(
            model=model,
            variant="rapid",
            messages=[{"role": "user", "content": "Bonjour"}],
            request_id="req-1",
        )

        self.assertEqual(request["requestId"], "req-1")
        self.assertEqual(request["site"], "qwen")
        self.assertEqual(request["url"], "https://chat.qwen.ai/")
        self.assertEqual(request["variant"], "rapid")
        self.assertIn("Bonjour", request["prompt"])

    def test_load_models_reads_json_catalog(self):
        models = load_models(
            """
            {
              "models": [
                {
                  "id": "qwen4-max",
                  "name": "Qwen4-Max",
                  "site": "qwen",
                  "url": "https://chat.qwen.ai/"
                }
              ]
            }
            """
        )

        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].id, "qwen4-max")


if __name__ == "__main__":
    unittest.main()
