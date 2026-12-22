NODE ?= node

.PHONY: test test-js test-config

test: test-js test-config

test-js:
	$(NODE) --test tests_js/*.test.js
	for file in extension/*.js; do $(NODE) --check "$$file"; done

test-config:
	$(NODE) -e "JSON.parse(require('fs').readFileSync('extension/manifest.json', 'utf8'))"
