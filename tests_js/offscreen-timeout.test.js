const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');

function runScript(context, file) {
  vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), context, { filename: file });
}

test('offscreen.js times out a pending WebSocket connection', async () => {
  const sent = [];
  const sockets = [];
  let connectionTimeout;

  class MockWebSocket {
    static OPEN = 1;

    constructor(url, protocols) {
      this.url = url;
      this.protocols = protocols;
      this.readyState = 0;
      sockets.push(this);
    }

    addEventListener() {}
    send() {}
    close() {}
  }

  const context = vm.createContext({
    console,
    URL,
    WebSocket: MockWebSocket,
    setTimeout: (callback, milliseconds) => {
      if (milliseconds === 10000) {
        connectionTimeout = callback;
      }
      return 1;
    },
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
        onMessage: { addListener: () => {} },
      },
    },
  });

  runScript(context, 'shared.js');
  runScript(context, 'offscreen.js');
  await new Promise((resolve) => setImmediate(resolve));

  assert.equal(sockets.length, 1);
  assert.equal(typeof connectionTimeout, 'function');

  connectionTimeout();
  assert.ok(sent.some((message) => (
    message.type === 'ws_status'
    && message.state === 'error'
    && message.message === 'Délai de connexion WebSocket dépassé'
  )));
});
