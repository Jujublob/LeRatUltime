const test = require('node:test');
const assert = require('node:assert/strict');

const {
  DEFAULT_SETTINGS,
  normalizeSettings,
  validateChatRequest,
  buildStatusMessage,
} = require('../extension/shared.js');

test('normalizeSettings applies local defaults', () => {
  const settings = normalizeSettings({});
  assert.equal(settings.wsUrl, DEFAULT_SETTINGS.wsUrl);
  assert.equal(settings.token, '');
  assert.equal(settings.requireConfirmation, true);
});

test('normalizeSettings keeps explicit values', () => {
  const settings = normalizeSettings({
    wsUrl: 'ws://127.0.0.1:9000',
    token: 'local-test-token',
    requireConfirmation: false,
  });
  assert.equal(settings.wsUrl, 'ws://127.0.0.1:9000');
  assert.equal(settings.token, 'local-test-token');
  assert.equal(settings.requireConfirmation, false);
});

test('normalizeSettings accepts private local WebSocket URLs', () => {
  const wsUrls = [
    'ws://192.168.1.20:8765',
    'ws://10.0.0.8:8765',
    'ws://172.16.0.8:8765',
    'ws://100.115.92.2:8765',
  ];
  for (const wsUrl of wsUrls) {
    assert.equal(normalizeSettings({ wsUrl }).wsUrl, wsUrl);
  }
});

test('normalizeSettings rejects non-local WebSocket URLs', () => {
  const wsUrls = [
    'wss://example.com/socket',
    'ws://8.8.8.8:8765',
    'ws://0.0.0.0:8765',
    'ws://172.32.0.1:8765',
  ];
  for (const wsUrl of wsUrls) {
    assert.throws(() => normalizeSettings({ wsUrl }), /localhost|IP locale privée/);
  }
});

test('validateChatRequest accepts a complete local request', () => {
  const request = validateChatRequest({
    type: 'chat_request',
    requestId: 'req-1',
    model: 'qwen4-max',
    site: 'qwen',
    url: 'https://chat.qwen.ai/',
    variant: 'rapid',
    prompt: 'Bonjour',
  });
  assert.equal(request.requestId, 'req-1');
});

test('validateChatRequest rejects non-HTTPS sites', () => {
  assert.throws(
    () => validateChatRequest({ url: 'http://chat.qwen.ai/', prompt: 'Bonjour' }),
    /HTTPS/
  );
});

test('buildStatusMessage includes request id and stage', () => {
  const message = buildStatusMessage('req-1', 'waiting_response', 'En attente');
  assert.deepEqual(message, {
    type: 'status',
    requestId: 'req-1',
    status: 'waiting_response',
    message: 'En attente',
  });
});
