.PHONY: check demo openapi docker
check:
	ruff check kintsugi tests
	mypy --strict kintsugi
	pytest --cov=kintsugi --cov-report=term-missing --cov-fail-under=85

demo:
	python3 -m kintsugi.demo.run

openapi:
	python3 -m kintsugi.openapi

docker:
	docker compose up --build
