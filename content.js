(() => {
  if (globalThis.__leratultimeContentLoaded) {
    return;
  }
  globalThis.__leratultimeContentLoaded = true;

  const variantLabels = {
    rapid: ['Rapide', 'Rapide ?'],
    reflection: ['Réflexion', 'Rafiné', 'Pensée'],
    auto: ['Auto'],
  };

  const sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

  function isVisible(element) {
    if (!element || element.disabled || element.readOnly) {
      return false;
    }
    const style = getComputedStyle(element);
    const rect = element.getBoundingClientRect();
    return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
  }

  function findEditor() {
    const selectors = [
      'textarea:not([disabled])',
      '[contenteditable="true"]',
      '[role="textbox"][aria-multiline="true"]',
    ];
    for (const selector of selectors) {
      const element = [...document.querySelectorAll(selector)].find(isVisible);
      if (element) {
        return element;
      }
    }
    return null;
  }

  function setEditorValue(editor, text) {
    editor.focus();
    if (editor instanceof HTMLTextAreaElement || editor instanceof HTMLInputElement) {
      const prototype = Object.getPrototypeOf(editor);
      const setter = Object.getOwnPropertyDescriptor(prototype, 'value')?.set;
      if (setter) {
        setter.call(editor, text);
      } else {
        editor.value = text;
      }
    } else {
      editor.textContent = text;
    }
    editor.dispatchEvent(new Event('input', { bubbles: true }));
    editor.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function findButton(labels) {
    const buttons = [...document.querySelectorAll('button, [role="button"]')];
    return buttons.find((button) => {
      if (!isVisible(button)) {
        return false;
      }
      const label = (button.getAttribute('aria-label') || button.innerText || '').trim();
      return labels.some((candidate) => label === candidate || label.includes(candidate));
    }) || null;
  }

  async function applyVariant(variant) {
    const labels = variantLabels[variant] || variantLabels.auto;
    const button = findButton(labels);
    if (!button) {
      return false;
    }
    button.click();
    await sleep(300);
    const options = [...document.querySelectorAll('[role="menuitem"], [role="option"], button, [role="button"]')]
      .filter((element) => element !== button && isVisible(element));
    const option = options.find((element) => {
      const label = (element.getAttribute('aria-label') || element.innerText || '').trim();
      return labels.some((candidate) => label === candidate || label.includes(candidate));
    });
    if (option) {
      option.click();
    }
    return true;
  }

  async function sendPrompt(editor) {
    const sendButton = document.querySelector('button[aria-label*="send" i], button[type="submit"]');
    if (sendButton && isVisible(sendButton) && !sendButton.disabled) {
      sendButton.click();
      return;
    }
    editor.dispatchEvent(new KeyboardEvent('keydown', {
      key: 'Enter',
      code: 'Enter',
      bubbles: true,
      cancelable: true,
    }));
  }

  function responseElements() {
    const selectors = [
      '[data-message-author="assistant"]',
      '[data-role="assistant"]',
      '.message.assistant',
      '.assistant-message',
      '.prose',
    ];
    return [...document.querySelectorAll(selectors.join(','))].filter(isVisible);
  }

  async function waitForResponse(initialTexts, timeout = 120000) {
    const started = Date.now();
    let lastText = '';
    let stableSince = Date.now();
    while (Date.now() - started < timeout) {
      const texts = responseElements()
        .map((element) => element.innerText.trim())
        .filter((text) => text && !initialTexts.has(text));
      const text = texts.at(-1) || '';
      if (text && text !== lastText) {
        lastText = text;
        stableSince = Date.now();
      }
      if (text && Date.now() - stableSince >= 2000) {
        return text;
      }
      await sleep(500);
    }
    throw new Error('Délai de réponse du site dépassé');
  }

  async function run(request) {
    const editor = findEditor();
    if (!editor) {
      throw new Error('Champ de saisie introuvable sur la page');
    }
    const variantSelected = await applyVariant(request.variant);
    if (!variantSelected && request.variant !== 'auto') {
      throw new Error(`Préférence ${request.variant} introuvable sur la page`);
    }
    const initialTexts = new Set(
      responseElements().map((element) => element.innerText.trim()).filter(Boolean)
    );
    setEditorValue(editor, request.prompt);
    chrome.runtime.sendMessage({
      source: 'content',
      type: 'status',
      requestId: request.requestId,
      status: 'typing',
      message: 'Prompt saisi dans Chrome',
    }).catch(() => {});
    await sleep(300);
    await sendPrompt(editor);
    chrome.runtime.sendMessage({
      source: 'content',
      type: 'status',
      requestId: request.requestId,
      status: 'waiting_response',
      message: 'En attente de la réponse du site',
    }).catch(() => {});
    return waitForResponse(initialTexts);
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message?.type !== 'LERATULTIME_RUN') {
      return;
    }
    run(message.request)
      .then((content) => sendResponse({ ok: true, content }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  });
})();
