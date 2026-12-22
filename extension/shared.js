const DEFAULT_SETTINGS = Object.freeze({
  wsUrl: 'ws://127.0.0.1:8765',
  token: '',
  requireConfirmation: true,
});

function normalizeSettings(settings = {}) {
  const wsUrl = typeof settings.wsUrl === 'string' && settings.wsUrl
    ? settings.wsUrl
    : DEFAULT_SETTINGS.wsUrl;
  const url = new URL(wsUrl);
  const localHosts = new Set(['127.0.0.1', 'localhost', '::1', '[::1]']);
  if (url.protocol !== 'ws:' || !localHosts.has(url.hostname)) {
    throw new Error('Le WebSocket doit utiliser ws:// sur 127.0.0.1, localhost ou ::1.');
  }
  return {
    wsUrl,
    token: typeof settings.token === 'string' ? settings.token : '',
    requireConfirmation: settings.requireConfirmation !== false,
  };
}

function validateChatRequest(request) {
  if (!request || typeof request !== 'object') {
    throw new Error('Requête invalide.');
  }
  const url = new URL(request.url);
  if (url.protocol !== 'https:') {
    throw new Error('Seules les URL HTTPS sont autorisées.');
  }
  if (!request.requestId || !request.model || !request.site || typeof request.prompt !== 'string') {
    throw new Error('La requête Chrome est incomplète.');
  }
  if (request.site !== 'qwen' || url.hostname !== 'chat.qwen.ai') {
    throw new Error('Ce prototype ne supporte que chat.qwen.ai.');
  }
  return request;
}

function buildStatusMessage(requestId, status, message = '') {
  return {
    type: 'status',
    requestId,
    status,
    message,
  };
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    DEFAULT_SETTINGS,
    normalizeSettings,
    validateChatRequest,
    buildStatusMessage,
  };
} else {
  globalThis.LeRatShared = {
    DEFAULT_SETTINGS,
    normalizeSettings,
    validateChatRequest,
    buildStatusMessage,
  };
}
