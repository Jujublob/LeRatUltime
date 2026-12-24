import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ModelConfig:
    id: str
    name: str
    site: str
    url: str


@dataclass(frozen=True)
class OpenCodeRequest:
    model: str
    messages: list[dict[str, str]]
    variant: str


def load_models(source: str) -> list[ModelConfig]:
    data = json.loads(source)
    models = []
    for item in data.get("models", []):
        model = ModelConfig(
            id=str(item["id"]),
            name=str(item.get("name", item["id"])),
            site=str(item["site"]),
            url=str(item["url"]),
        )
        if not model.id or not model.site or not model.url.startswith("https://"):
            raise ValueError("Chaque modèle doit avoir un id, un site et une URL HTTPS")
        models.append(model)
    if not models:
        raise ValueError("Le catalogue doit contenir au moins un modèle")
    return models


def parse_opencode_request(payload: dict[str, Any]) -> OpenCodeRequest:
    model = payload.get("model")
    messages = payload.get("messages")
    if not isinstance(model, str) or not model:
        raise ValueError("model est obligatoire")
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages doit être une liste non vide")
    normalized = []
    for message in messages:
        if not isinstance(message, dict):
            raise ValueError("Chaque message doit être un objet")
        role = message.get("role")
        content = message.get("content")
        if not isinstance(role, str) or not isinstance(content, str):
            raise ValueError("Chaque message doit avoir un role et un content texte")
        normalized.append({"role": role, "content": content})
    variant = payload.get("chrome_acp_variant", "reflection")
    if variant not in {"rapid", "reflection", "auto"}:
        raise ValueError("chrome_acp_variant doit être rapid, reflection ou auto")
    return OpenCodeRequest(model=model, messages=normalized, variant=variant)


def build_prompt(messages: list[dict[str, str]]) -> str:
    return "\n\n".join(
        f"[{message['role']}]\n{message['content']}\n[/{message['role']}]"
        for message in messages
    )
