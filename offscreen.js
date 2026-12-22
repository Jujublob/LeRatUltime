const { normalizeSettings } = globalThis.LeRatShared;
let socket = null;
let reconnectTimer = null;
let connectionTimer = null;
let settings = null;

function reportStatus(state, message = '') {
  chrome.runtime.sendMessage({
    source: 'offscreen',
    type: 'ws_status',
    state,
    message,
  }).catch(() => {});
}

function connect() {
  if (!settings) {
    return;
  }
  if (!settings.token) {
    reportStatus('error', 'Renseigne le jeton local dans les options');
    return;
  }
  if (socket) {
    socket.close();
    socket = null;
  }
  if (reconnectTimer) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  if (connectionTimer) {
    clearTimeout(connectionTimer);
    connectionTimer = null;
  }
  reportStatus('connecting', 'Connexion au serveur Termux local');
  const subprotocol = `leratultime.${settings.token}`;
  const currentSocket = new WebSocket(settings.wsUrl, subprotocol);
  socket = currentSocket;
  connectionTimer = setTimeout(() => {
    connectionTimer = null;
    if (socket === currentSocket && currentSocket.readyState !== WebSocket.OPEN) {
      reportStatus('error', 'Délai de connexion WebSocket dépassé');
      currentSocket.close();
    }
  }, 10000);
  currentSocket.addEventListener('open', () => {
    if (socket !== currentSocket) {
      return;
    }
    if (connectionTimer) {
      clearTimeout(connectionTimer);
      connectionTimer = null;
    }
    reportStatus('connected', 'WebSocket connecté');
    currentSocket.send(JSON.stringify({ type: 'status', status: 'connected' }));
  });
  currentSocket.addEventListener('message', (event) => {
    if (socket !== currentSocket) {
      return;
    }
    let message;
    try {
      message = JSON.parse(event.data);
    } catch {
      reportStatus('error', 'Message WebSocket invalide');
      return;
    }
    chrome.runtime.sendMessage({
      source: 'offscreen',
      type: 'ws_message',
      message,
    }).catch(() => {});
  });
  currentSocket.addEventListener('close', (event) => {
    if (socket !== currentSocket) {
      return;
    }
    if (connectionTimer) {
      clearTimeout(connectionTimer);
      connectionTimer = null;
    }
    socket = null;
    reportStatus('disconnected', `WebSocket fermé — ${event.reason || `code ${event.code}`}`);
    reconnectTimer = setTimeout(connect, 2000);
  });
  currentSocket.addEventListener('error', () => {
    if (socket === currentSocket) {
      if (connectionTimer) {
        clearTimeout(connectionTimer);
        connectionTimer = null;
      }
      reportStatus('error', 'Impossible de joindre le serveur Termux local');
    }
  });
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.source !== 'background') {
    return;
  }
  if (message.type === 'send_ws') {
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify(message.message));
      sendResponse({ ok: true });
    } else {
      sendResponse({ ok: false, error: 'WebSocket non connecté' });
    }
    return;
  }
  if (message.type === 'settings_updated') {
    settings = normalizeSettings(message.settings);
    connect();
    sendResponse({ ok: true });
  }
});

chrome.runtime.sendMessage({ source: 'offscreen', type: 'settings_request' })
  .then((response) => {
    settings = normalizeSettings(response?.settings || {});
    connect();
  })
  .catch((error) => reportStatus('error', error.message));
