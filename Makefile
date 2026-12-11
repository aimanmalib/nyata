.PHONY: test lint run bench

test:
	bash scripts/gerbang-ujian.sh

lint:
	uv run --frozen ruff check .

run:
	uv run --frozen uvicorn nyata.app:app --reload --port 8000

bench:
	uv run --frozen python bench/run.py
