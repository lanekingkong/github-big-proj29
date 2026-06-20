.PHONY: help install install-dev test test-cov lint format clean build run docker-build docker-up docker-down docs

help:  ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## Install production dependencies
	pip install -e .

install-dev:  ## Install development dependencies
	pip install -e ".[dev]"

test:  ## Run tests
	pytest

test-cov:  ## Run tests with coverage report
	pytest --cov=skillforge --cov-report=term-missing --cov-report=html

test-cov-xml:  ## Run tests with XML coverage (for CI)
	pytest --cov=skillforge --cov-report=xml

lint:  ## Run linters
	ruff check src/ tests/
	mypy src/

format:  ## Format code
	ruff format src/ tests/
	isort src/ tests/

clean:  ## Clean build artifacts
	rm -rf build/ dist/ *.egg-info/ .pytest_cache/ .mypy_cache/ .ruff_cache/
	rm -rf htmlcov/ .coverage coverage.xml
	find . -type d -name __pycache__ -exec rm -rf {} +

build:  ## Build distribution packages
	python -m build

run:  ## Run the API server locally
	uvicorn skillforge.api:app --host 0.0.0.0 --port 8000 --reload

run-worker:  ## Run the Celery worker
	celery -A skillforge.worker worker --loglevel=info

docker-build:  ## Build Docker image
	docker build -t skillforge:latest .

docker-up:  ## Start all services with Docker Compose
	docker compose up -d

docker-down:  ## Stop all Docker Compose services
	docker compose down

docker-logs:  ## View Docker Compose logs
	docker compose logs -f

docs:  ## Build documentation
	mkdocs build

docs-serve:  ## Serve documentation locally
	mkdocs serve

shell:  ## Open Python REPL with SkillForge loaded
	python -c "from skillforge import SkillForgeEngine; print('SkillForge ready')" && python
