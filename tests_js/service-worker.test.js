const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

test('shared.js supports classic service worker consumers', () => {
  const context = vm.createContext({});
  const source = fs.readFileSync(require.resolve('../shared.js'), 'utf8');

  vm.runInContext(source, context, { filename: 'shared.js' });
  assert.doesNotThrow(() => {
    vm.runInContext(
      'const { normalizeSettings, validateChatRequest, buildStatusMessage } = globalThis.LeRatShared;',
      context,
    );
  });
});
