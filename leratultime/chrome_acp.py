import asyncio
import json
import re
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from .protocol import ModelConfig, build_prompt


StatusCallback = Callable[[str, str], None]


class ChromeACPError(RuntimeError):
    pass


class ChromeACPClient:
    def __init__(self, base_url: str, timeout: float = 30) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._next_id = 0

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        self._next_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
        request = urllib.request.Request(
            f"{self.base_url}/mcp",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise ChromeACPError(f"Chrome ACP a répondu HTTP {error.code}: {detail}") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise ChromeACPError(f"Chrome ACP est injoignable sur {self.base_url}: {error}") from error
        if not isinstance(result, dict):
            raise ChromeACPError("Réponse MCP invalide")
        if "error" in result:
            message = result["error"].get("message", "Erreur MCP") if isinstance(result["error"], dict) else str(result["error"])
            raise ChromeACPError(message)
        tool_result = result.get("result")
        if not isinstance(tool_result, dict):
            raise ChromeACPError("Résultat MCP invalide")
        return tool_result

    @staticmethod
    def _text(result: dict[str, Any]) -> str:
        for item in result.get("content", []):
            if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str):
                return item["text"]
        return ""

    def list_tabs(self) -> list[dict[str, Any]]:
        result = self.call_tool("browser_tabs")
        if result.get("isError"):
            raise ChromeACPError(self._text(result) or "browser_tabs a échoué")
        text = self._text(result)
        tabs = []
        pattern = re.compile(
            r"^- \*\*Tab (\d+)\*\*(?: \(active\))?: (.*)\n  URL: (.*)$",
            re.MULTILINE,
        )
        for match in pattern.finditer(text):
            tabs.append(
                {
                    "id": int(match.group(1)),
                    "title": match.group(2),
                    "url": match.group(3),
                }
            )
        return tabs

    def read_tab(self, tab_id: int) -> dict[str, Any]:
        result = self.call_tool("browser_read", {"tabId": tab_id})
        if result.get("isError"):
            raise ChromeACPError(self._text(result) or "browser_read a échoué")
        text = self._text(result)
        url = re.search(r"^- URL: (.*)$", text, re.MULTILINE)
        title = re.search(r"^- Title: (.*)$", text, re.MULTILINE)
        dom = re.search(r"## Page Content\n+(.*)$", text, re.DOTALL)
        return {
            "tabId": tab_id,
            "url": url.group(1) if url else "",
            "title": title.group(1) if title else "",
            "dom": dom.group(1) if dom else "",
        }

    def execute(self, tab_id: int, script: str) -> Any:
        result = self.call_tool("browser_execute", {"tabId": tab_id, "script": script})
        text = self._text(result)
        if result.get("isError"):
            error = re.search(r"## Script Error\n+(.*)$", text, re.DOTALL)
            raise ChromeACPError(error.group(1).strip() if error else text or "browser_execute a échoué")
        match = re.search(r"## Script Result\n+```(?:json)?\n(.*?)\n```", text, re.DOTALL)
        if not match:
            return None
        raw = match.group(1)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw

    def find_tab(self, url_prefix: str) -> dict[str, Any]:
        for tab in self.list_tabs():
            if tab["url"].startswith(url_prefix):
                return tab
        raise ChromeACPError(
            f"Ouvrez {url_prefix} dans Chrome, puis connectez l’extension officielle Chrome ACP"
        )


PAGE_HELPERS = r"""
const visible = (element) => {
  if (!element || !(element instanceof HTMLElement) || element.hidden) return false;
  const htmlElement = element;
  if (htmlElement.disabled || htmlElement.readOnly) return false;
  const style = getComputedStyle(element);
  const rect = element.getBoundingClientRect();
  return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
};
const findButton = (labels) => {
  const buttons = [...document.querySelectorAll('button, [role="button"]')];
  return buttons.find((button) => {
    if (!visible(button)) return false;
    const label = (button.getAttribute('aria-label') || button.textContent || '').trim();
    return labels.some((candidate) => label === candidate || label.includes(candidate));
  }) || null;
};
const findEditor = () => {
  const selectors = ['textarea:not([disabled])', '[contenteditable="true"]', '[role="textbox"][aria-multiline="true"]'];
  for (const selector of selectors) {
    const element = [...document.querySelectorAll(selector)].find(visible);
    if (element) return element;
  }
  return null;
};
const setEditorValue = (editor, text) => {
  editor.focus();
  if (editor instanceof HTMLTextAreaElement || editor instanceof HTMLInputElement) {
    const prototype = Object.getPrototypeOf(editor);
    const setter = Object.getOwnPropertyDescriptor(prototype, 'value')?.set;
    if (setter) setter.call(editor, text);
    else editor.value = text;
  } else {
    editor.textContent = text;
  }
  editor.dispatchEvent(new Event('input', { bubbles: true }));
  editor.dispatchEvent(new Event('change', { bubbles: true }));
};
const responseTexts = () => {
  const selectors = ['[data-message-author="assistant"]', '[data-role="assistant"]', '.message.assistant', '.assistant-message', '.prose'];
  return [...document.querySelectorAll(selectors.join(','))]
    .filter(visible)
    .map((element) => element.textContent?.trim() || '')
    .filter(Boolean);
};
const recaptchaState = () => {
  const widget = document.querySelector('.g-recaptcha, [data-sitekey]');
  const visibleWidget = widget && visible(widget) ? widget : null;
  const frame = [...document.querySelectorAll('iframe[src*="recaptcha"]')].find(visible) || null;
  const api = window.grecaptcha;
  let solved = false;
  if (visibleWidget && api && typeof api.getResponse === 'function') {
    try { solved = Boolean(api.getResponse()); } catch {}
  }
  return { present: Boolean(visibleWidget || frame), solved };
};
"""

NEW_CHAT_SCRIPT = PAGE_HELPERS + r"""
// leratultime: new-chat
const button = findButton(['New chat', 'New conversation', 'Nouveau chat', 'Nouvelle conversation']);
if (!button) return { ok: false, reason: 'new_chat_not_found' };
button.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
return { ok: true };
"""

RECAPTCHA_SCRIPT = PAGE_HELPERS + r"""
// leratultime: recaptcha
return recaptchaState();
"""

RESPONSE_SCRIPT = PAGE_HELPERS + r"""
// leratultime: response
return { texts: responseTexts() };
"""


def variant_script(variant: str, stage: str) -> str:
    labels = {
        "rapid": ["Rapide"],
        "reflection": ["Réflexion", "Rafiné", "Pensée"],
        "auto": ["Auto"],
    }[variant]
    encoded = json.dumps(labels, ensure_ascii=False)
    if stage == "open":
        return PAGE_HELPERS + f"""
// leratultime: variant-open
const button = findButton({encoded});
if (!button) return {{ ok: false, reason: 'variant_not_found' }};
button.dispatchEvent(new MouseEvent('click', {{ bubbles: true, cancelable: true, view: window }}));
return {{ ok: true }};
"""
    return PAGE_HELPERS + f"""
// leratultime: variant-select
const labels = {encoded};
const options = [...document.querySelectorAll('[role="menuitem"], [role="option"], button, [role="button"]')].filter((element) => visible(element));
const option = options.find((element) => {{
  const label = (element.getAttribute('aria-label') || element.textContent || '').trim();
  return labels.some((candidate) => label === candidate || label.includes(candidate));
}});
if (!option) return {{ ok: false, reason: 'variant_option_not_found' }};
option.dispatchEvent(new MouseEvent('click', {{ bubbles: true, cancelable: true, view: window }}));
return {{ ok: true }};
"""


def set_prompt_script(prompt: str) -> str:
    encoded = json.dumps(prompt, ensure_ascii=False)
    return PAGE_HELPERS + f"""
// leratultime: set-prompt
const editor = findEditor();
if (!editor) return {{ ok: false, reason: 'editor_not_found' }};
setEditorValue(editor, {encoded});
return {{ ok: true }};
"""


SEND_PROMPT_SCRIPT = PAGE_HELPERS + r"""
// leratultime: send-prompt
const button = [...document.querySelectorAll('button[aria-label*="send" i], button[type="submit"]')]
  .find((element) => visible(element) && !element.disabled);
if (button) {
  button.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
  return { ok: true, method: 'button' };
}
const editor = findEditor();
if (!editor) return { ok: false, reason: 'editor_not_found' };
editor.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', bubbles: true, cancelable: true }));
return { ok: true, method: 'enter' };
"""


class ChromeACPBridge:
    def __init__(
        self,
        *,
        client: ChromeACPClient,
        models: list[ModelConfig],
        timeout: float = 180,
        poll_interval: float = 1.0,
        stable_seconds: float = 2.0,
        response_timeout: float = 120,
        recaptcha_timeout: float = 120,
    ) -> None:
        self.client = client
        self.models = {model.id: model for model in models}
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.stable_seconds = stable_seconds
        self.response_timeout = response_timeout
        self.recaptcha_timeout = recaptcha_timeout
        self._loop: asyncio.AbstractEventLoop | None = None
        self.last_status: dict[str, Any] | None = None

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()

    async def stop(self) -> None:
        self._loop = None

    def check_connection(self) -> bool:
        try:
            self.client.list_tabs()
            self.last_status = {"type": "status", "status": "connected", "message": "Chrome ACP connecté"}
            return True
        except ChromeACPError:
            return False

    async def request_completion(
        self,
        *,
        model: ModelConfig,
        variant: str,
        messages: list[dict[str, str]],
        on_status: StatusCallback | None = None,
    ) -> dict[str, Any]:
        if self._loop is None:
            raise RuntimeError("Le pont Chrome ACP n’est pas démarré")
        return await asyncio.to_thread(
            self._request_completion_sync,
            model,
            variant,
            messages,
            on_status,
        )

    def _request_completion_sync(
        self,
        model: ModelConfig,
        variant: str,
        messages: list[dict[str, str]],
        on_status: StatusCallback | None,
    ) -> dict[str, Any]:
        def status(name: str, message: str) -> None:
            self.last_status = {"type": "status", "status": name, "message": message}
            if on_status is not None:
                on_status(name, message)

        tab = self.client.find_tab(model.url)
        tab_id = int(tab["id"])
        status("navigating", f"Utilisation de l’onglet Chrome ACP {tab_id}")

        status("new_chat", "Ouverture d’un nouveau chat Qwen")
        new_chat = self.client.execute(tab_id, NEW_CHAT_SCRIPT) or {}
        if new_chat.get("ok") is False and new_chat.get("reason") == "new_chat_not_found":
            status("new_chat_unavailable", "Nouveau chat introuvable ; conversation existante utilisée")
        time.sleep(0.5)

        self._wait_for_recaptcha(tab_id, status)
        self._apply_variant(tab_id, variant, status)

        initial_result = self.client.execute(tab_id, RESPONSE_SCRIPT) or {}
        initial_texts = set(initial_result.get("texts", []))

        status("typing", "Prompt saisi dans Chrome")
        prompt = build_prompt(messages)
        set_result = self.client.execute(tab_id, set_prompt_script(prompt)) or {}
        if set_result.get("ok") is not True:
            raise ChromeACPError("Champ de saisie introuvable sur la page Qwen")
        time.sleep(0.3)

        status("sending", "Envoi du prompt dans Chrome")
        send_result = self.client.execute(tab_id, SEND_PROMPT_SCRIPT) or {}
        if send_result.get("ok") is not True:
            raise ChromeACPError("Impossible d’envoyer le prompt dans Chrome")

        status("waiting_response", "En attente de la réponse du site")
        content = self._wait_for_response(tab_id, initial_texts, status)
        status("extraction", "Réponse extraite de Chrome")
        return {"content": content, "model": model.id}

    def _wait_for_recaptcha(self, tab_id: int, status: StatusCallback) -> None:
        started = time.monotonic()
        waiting = False
        while True:
            state = self.client.execute(tab_id, RECAPTCHA_SCRIPT) or {}
            present = bool(state.get("present"))
            solved = bool(state.get("solved"))
            if present and not solved:
                if not waiting:
                    status("recaptcha", "reCAPTCHA détecté, cliquez manuellement")
                    waiting = True
            else:
                if waiting:
                    status("recaptcha_resolved", "reCAPTCHA résolu")
                return
            if time.monotonic() - started >= self.recaptcha_timeout:
                raise ChromeACPError("reCAPTCHA détecté, cliquez manuellement puis réessayez")
            time.sleep(self.poll_interval)

    def _apply_variant(self, tab_id: int, variant: str, status: StatusCallback) -> None:
        status("variant", f"Sélection de la variante {variant}")
        opened = self.client.execute(tab_id, variant_script(variant, "open")) or {}
        if opened.get("ok") is not True:
            if variant == "auto":
                status("variant_unavailable", "Variante Auto non disponible ; sélection par défaut")
                return
            raise ChromeACPError(f"Préference {variant} introuvable sur la page")
        time.sleep(0.3)
        selected = self.client.execute(tab_id, variant_script(variant, "select")) or {}
        if selected.get("ok") is not True:
            if variant == "auto":
                status("variant_unavailable", "Option Auto non disponible ; sélection par défaut")
                return
            raise ChromeACPError(f"Option {variant} introuvable sur la page")

    def _wait_for_response(
        self,
        tab_id: int,
        initial_texts: set[str],
        status: StatusCallback,
    ) -> str:
        started = time.monotonic()
        last_text = ""
        stable_since = started
        while time.monotonic() - started < self.response_timeout:
            result = self.client.execute(tab_id, RESPONSE_SCRIPT) or {}
            texts = [text for text in result.get("texts", []) if text and text not in initial_texts]
            text = texts[-1] if texts else ""
            if text and text != last_text:
                last_text = text
                stable_since = time.monotonic()
            if text and time.monotonic() - stable_since >= self.stable_seconds:
                return text
            time.sleep(self.poll_interval)
        raise ChromeACPError("Délai de réponse du site dépassé")
