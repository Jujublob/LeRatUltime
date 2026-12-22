(() => {
  const DEFAULT_SETTINGS = Object.freeze({
    wsUrl: 'ws://127.0.0.1:8765',
    token: '',
    requireConfirmation: true,
  });

  function isPrivateIPv4(hostname) {
    const parts = hostname.split('.');
    if (parts.length !== 4 || parts.some((part) => !/^\d{1,3}$/.test(part) || Number(part) > 255)) {
      return false;
    }
    const [first, second] = parts.map(Number);
    return first === 10
      || (first === 172 && second >= 16 && second <= 31)
      || (first === 192 && second === 168)
      || (first === 100 && second >= 64 && second <= 127);
  }

  function normalizeSettings(settings = {}) {
    const wsUrl = typeof settings.wsUrl === 'string' && settings.wsUrl
      ? settings.wsUrl
      : DEFAULT_SETTINGS.wsUrl;
    const url = new URL(wsUrl);
    const localHosts = new Set(['127.0.0.1', 'localhost', '::1', '[::1]']);
    if (url.protocol !== 'ws:' || (!localHosts.has(url.hostname) && !isPrivateIPv4(url.hostname))) {
      throw new Error('Le WebSocket doit utiliser ws:// sur localhost ou une IP locale privée.');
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

  const api = {
    DEFAULT_SETTINGS,
    normalizeSettings,
    validateChatRequest,
    buildStatusMessage,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    globalThis.LeRatShared = api;
  }
})();
