setup:
	./scripts/setup.sh
run:
	./scripts/start.sh
demo:
	BACKEND_PORT=$${BACKEND_PORT:-18000} FRONTEND_PORT=$${FRONTEND_PORT:-5173} ./scripts/start.sh --demo
test:
	.venv/bin/python -m pytest -q
check:
	./scripts/check.sh
verify:
	.venv/bin/python scripts/verify.py
browser-check:
	@mkdir -p data
	@node frontend/scripts/browser_smoke.mjs > data/browser-check.log 2>&1 || { cat data/browser-check.log; echo 'Details: data/browser-check.log'; exit 1; }
	@cat data/browser-check.log
demo-setup:
	./scripts/demo-setup.sh
demo-prepare: browser-check
	(cd frontend && npm run build)
	.venv/bin/python scripts/demo_control.py prepare

demo-preflight:
	@mkdir -p data
	@node frontend/scripts/browser_smoke.mjs > data/browser-check.log 2>&1 && echo 'Browser: PASS' || echo 'Browser: unavailable; see data/browser-check.log (existing valid certificates may still work).'
	.venv/bin/python scripts/demo_control.py preflight
stop:
	./scripts/stop.sh
