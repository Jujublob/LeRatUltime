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

test('normalizeSettings rejects non-local WebSocket URLs', () => {
  assert.throws(
    () => normalizeSettings({ wsUrl: 'wss://example.com/socket' }),
    /127\.0\.0\.1|localhost|::1/
  );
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
