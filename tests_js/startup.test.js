const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');

function runScript(context, file) {
  vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), context, { filename: file });
}

function flushPromises() {
  return new Promise((resolve) => setImmediate(resolve));
}

test('offscreen.js requests settings without using chrome.storage', async () => {
  const sent = [];
  const sockets = [];
  let messageListener;

  class MockWebSocket {
    static OPEN = 1;

    constructor(url, protocols) {
      this.url = url;
      this.protocols = protocols;
      this.readyState = 0;
      sockets.push(this);
    }

    addEventListener() {}
    send(message) {
      this.sent = this.sent || [];
      this.sent.push(message);
    }
    close() {}
  }

  const context = vm.createContext({
    console,
    URL,
    WebSocket: MockWebSocket,
    setTimeout: () => 1,
    clearTimeout: () => {},
    chrome: {
      runtime: {
        sendMessage: async (message) => {
          sent.push(message);
          if (message.type === 'settings_request') {
            return {
              settings: {
                wsUrl: 'ws://100.115.92.2:8765',
                token: 'test-token',
                requireConfirmation: true,
              },
            };
          }
          return {};
        },
        onMessage: { addListener: (listener) => { messageListener = listener; } },
      },
    },
  });

  runScript(context, 'shared.js');
  runScript(context, 'offscreen.js');
  await flushPromises();

  assert.ok(sent.some((message) => message.type === 'settings_request'));
  assert.equal(sockets.length, 1);
  assert.equal(sockets[0].url, 'ws://100.115.92.2:8765');
  assert.equal(sockets[0].protocols, 'leratultime.test-token');

  let response;
  const message = { source: 'background', type: 'send_ws', message: { type: 'status' } };
  messageListener(message, {}, (value) => { response = value; });
  assert.deepEqual({ ...response }, { ok: false, error: 'WebSocket non connecté' });

  sockets[0].readyState = MockWebSocket.OPEN;
  messageListener(message, {}, (value) => { response = value; });
  assert.deepEqual({ ...response }, { ok: true });
  assert.equal(sockets[0].sent.length, 1);
});

test('background.js answers offscreen settings requests', async () => {
  let messageListener;
  let response;
  const settings = {
    wsUrl: 'ws://100.115.92.2:8765',
    token: 'test-token',
    requireConfirmation: true,
  };
  const context = vm.createContext({
    console,
    URL,
    setTimeout,
    clearTimeout,
    importScripts: (file) => runScript(context, file),
    chrome: {
      storage: {
        local: {
          get: async () => ({ leratultimeSettings: settings }),
          set: async () => {},
        },
        session: {
          get: async () => ({}),
          set: async () => {},
        },
      },
      offscreen: {
        hasDocument: async () => true,
        createDocument: async () => {},
        Reason: { WORKERS: 'WORKERS' },
      },
      runtime: {
        onMessage: { addListener: (listener) => { messageListener = listener; } },
        onInstalled: { addListener: () => {} },
        onStartup: { addListener: () => {} },
        sendMessage: async (message) => (
          message.type === 'settings_updated'
            ? { ok: false, error: 'WebSocket non connecté' }
            : {}
        ),
        getURL: (value) => value,
        openOptionsPage: () => {},
      },
      tabs: {
        query: async () => [],
        create: async () => ({}),
        update: async () => {},
        get: async () => ({}),
        sendMessage: async () => ({}),
      },
      scripting: { executeScript: async () => {} },
      action: { onClicked: { addListener: () => {} } },
    },
  });
  context.self = context;

  runScript(context, 'background.js');
  assert.equal(typeof messageListener, 'function');

  const returnValue = messageListener(
    { source: 'offscreen', type: 'settings_request' },
    {},
    (value) => { response = value; },
  );
  assert.equal(returnValue, true);
  await flushPromises();

  assert.deepEqual({ ...response.settings }, settings);

  response = undefined;
  messageListener(
    { type: 'settings_updated', settings: {} },
    {},
    (value) => { response = value; },
  );
  await flushPromises();

  assert.deepEqual({ ...response }, { ok: false, error: 'WebSocket non connecté' });
});
