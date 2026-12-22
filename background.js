importScripts('shared.js');

const { normalizeSettings, validateChatRequest, buildStatusMessage } = self.LeRatShared;
let offscreenReady = null;

async function getPendingRequests() {
  const result = await chrome.storage.session.get('pendingRequests');
  return result.pendingRequests || {};
}

async function setPendingRequests(requests) {
  await chrome.storage.session.set({ pendingRequests: requests });
}

function ensureOffscreen() {
  if (!offscreenReady) {
    offscreenReady = (async () => {
      const documents = await chrome.offscreen.hasDocument();
      if (!documents) {
        await chrome.offscreen.createDocument({
          url: 'offscreen.html',
          reasons: [chrome.offscreen.Reason.WORKERS],
          justification: 'Maintenir la connexion WebSocket locale vers Termux.',
        });
      }
    })().finally(() => {
      offscreenReady = null;
    });
  }
  return offscreenReady;
}

async function sendToTermux(message) {
  await ensureOffscreen();
  const response = await chrome.runtime.sendMessage({ source: 'background', type: 'send_ws', message });
  if (!response?.ok) {
    throw new Error(response?.error || 'Message non envoyé à l’extension');
  }
}

async function getSettings() {
  const result = await chrome.storage.local.get('leratultimeSettings');
  return normalizeSettings(result.leratultimeSettings || {});
}

async function findOrCreateTab(url) {
  const tabs = await chrome.tabs.query({ url: 'https://chat.qwen.ai/*' });
  const existing = tabs.find((tab) => tab.id !== undefined);
  if (existing) {
    if (existing.url !== url) {
      await chrome.tabs.update(existing.id, { url });
    }
    return existing.id;
  }
  const tab = await chrome.tabs.create({ url });
  return tab.id;
}

async function waitForTab(tabId, timeout = 30000) {
  const started = Date.now();
  while (Date.now() - started < timeout) {
    const tab = await chrome.tabs.get(tabId);
    if (tab.status === 'complete' && tab.url?.startsWith('https://chat.qwen.ai/')) {
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error('Chargement de la page Qwen expiré');
}

async function executeRequest(request) {
  try {
    await sendToTermux(buildStatusMessage(request.requestId, 'navigating', 'Ouverture de Qwen dans Chrome'));
    const tabId = await findOrCreateTab(request.url);
    await waitForTab(tabId);
    await chrome.scripting.executeScript({
      target: { tabId },
      files: ['content.js'],
    });
    const result = await chrome.tabs.sendMessage(tabId, {
      type: 'LERATULTIME_RUN',
      request,
    });
    if (!result?.ok) {
      throw new Error(result?.error || 'Échec du script de page');
    }
    await sendToTermux({
      type: 'chat_response',
      requestId: request.requestId,
      ok: true,
      content: result.content,
      model: request.model,
    });
  } catch (error) {
    await sendToTermux({
      type: 'chat_response',
      requestId: request.requestId,
      ok: false,
      error: error.message,
    });
  }
}

async function handleChatRequest(request) {
  try {
    validateChatRequest(request);
  } catch (error) {
    await sendToTermux({
      type: 'chat_response',
      requestId: request?.requestId || 'unknown',
      ok: false,
      error: error.message,
    });
    return;
  }
  const settings = await getSettings();
  if (!settings.requireConfirmation) {
    await executeRequest(request);
    return;
  }
  const pendingRequests = await getPendingRequests();
  pendingRequests[request.requestId] = request;
  await setPendingRequests(pendingRequests);
  const url = chrome.runtime.getURL(`confirm.html?requestId=${encodeURIComponent(request.requestId)}`);
  await chrome.tabs.create({ url });
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  (async () => {
    if (message?.source === 'offscreen' && message.type === 'settings_request') {
      const settings = await getSettings();
      sendResponse({ settings });
      return;
    }
    if (message?.source === 'offscreen' && message.type === 'ws_message') {
      if (message.message?.type === 'chat_request') {
        await handleChatRequest(message.message);
      }
      return;
    }
    if (message?.source === 'offscreen' && message.type === 'ws_status') {
      await chrome.storage.local.set({ leratultimeConnection: { state: message.state, message: message.message } });
      return;
    }
    if (message?.source === 'content' && message.type === 'status') {
      await sendToTermux({
        type: 'status',
        requestId: message.requestId,
        status: message.status,
        message: message.message,
      });
      return;
    }
    if (message?.type === 'get_pending_request') {
      const pendingRequests = await getPendingRequests();
      sendResponse({ request: pendingRequests[message.requestId] || null });
      return;
    }
    if (message?.type === 'confirm_response') {
      const pendingRequests = await getPendingRequests();
      const request = pendingRequests[message.requestId];
      delete pendingRequests[message.requestId];
      await setPendingRequests(pendingRequests);
      if (request) {
        if (message.approved) {
          await executeRequest(request);
        } else {
          await sendToTermux({
            type: 'chat_response',
            requestId: request.requestId,
            ok: false,
            error: 'Action refusée par l’utilisateur',
          });
        }
      }
      sendResponse({ ok: true });
      return;
    }
    if (message?.type === 'settings_updated') {
      await ensureOffscreen();
      const response = await chrome.runtime.sendMessage({ source: 'background', type: 'settings_updated', settings: message.settings });
      sendResponse(response || { ok: true });
      return;
    }
    sendResponse({ ok: true });
  })().catch((error) => sendResponse({ ok: false, error: error.message }));
  return true;
});

chrome.action.onClicked.addListener(() => {
  chrome.runtime.openOptionsPage();
});

chrome.runtime.onInstalled.addListener(() => {
  ensureOffscreen().catch(() => {});
});

chrome.runtime.onStartup.addListener(() => {
  ensureOffscreen().catch(() => {});
});

ensureOffscreen().catch(() => {});
