const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');

function runScript(context, file) {
  vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), context, { filename: file });
}

test('background.js shares offscreen creation between concurrent callers', async () => {
  let messageListener;
  let createCount = 0;
  let resolveCreation;
  const creation = new Promise((resolve) => { resolveCreation = resolve; });
  const context = vm.createContext({
    console,
    URL,
    setTimeout,
    clearTimeout,
    importScripts: (file) => runScript(context, file),
    chrome: {
      storage: {
        local: { get: async () => ({}), set: async () => {} },
        session: { get: async () => ({}), set: async () => {} },
      },
      offscreen: {
        hasDocument: async () => false,
        createDocument: () => {
          createCount += 1;
          return creation;
        },
        Reason: { WORKERS: 'WORKERS' },
      },
      runtime: {
        onMessage: { addListener: (listener) => { messageListener = listener; } },
        onInstalled: { addListener: () => {} },
        onStartup: { addListener: () => {} },
        sendMessage: async () => ({}),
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
  const message = { type: 'settings_updated', settings: {} };
  messageListener(message, {}, () => {});
  messageListener(message, {}, () => {});
  await new Promise((resolve) => setImmediate(resolve));

  assert.equal(createCount, 1);
  resolveCreation();
  await new Promise((resolve) => setImmediate(resolve));
});
