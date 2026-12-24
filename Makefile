.PHONY: install run test check docker-up docker-down

install:
	python -m pip install -r requirements-dev.txt

run:
	python main.py

test:
	python -m pytest -q

check:
	ruff check src main.py tests
	python -m compileall -q src main.py tests
	python -m pytest -q

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
