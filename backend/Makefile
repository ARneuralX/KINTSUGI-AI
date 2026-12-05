.PHONY: check demo openapi docker
check:
	ruff check kintsugi tests
	mypy --strict kintsugi
	pytest --cov=kintsugi --cov-report=term-missing --cov-fail-under=85
	@if command -v node >/dev/null 2>&1; then node --test frontend/tests/*.test.mjs; else echo "Node.js unavailable; frontend reducer tests skipped"; fi

demo:
	python3 -m kintsugi.demo.run

openapi:
	python3 -m kintsugi.openapi

docker:
	docker compose up --build
