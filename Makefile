# GetGSA Makefile

.PHONY: install test run clean lint format help

# Default target
help:
	@echo "Available commands:"
	@echo "  install    - Install dependencies"
	@echo "  test       - Run all tests"
	@echo "  run        - Start the development server"
	@echo "  clean      - Clean up generated files"
	@echo "  lint       - Run linting checks"
	@echo "  format     - Format code"
	@echo "  setup-env  - Set up environment file"

# Install dependencies
install:
	pip install -r requirements.txt

# Set up environment file
setup-env:
	@if [ ! -f .env ]; then \
		echo "Creating .env file from template..."; \
		cp env.example .env; \
		echo "Please edit .env and add your OpenAI API key"; \
	else \
		echo ".env file already exists"; \
	fi

# Run tests
test:
	python -m pytest tests/ -v --tb=short

# Run specific test files
test-pii:
	python -m pytest tests/test_pii_redaction.py -v

test-compliance:
	python -m pytest tests/test_compliance_rules.py -v

test-rag:
	python -m pytest tests/test_rag_service.py -v

test-api:
	python -m pytest tests/test_api_endpoints.py -v

# Run development server
run:
	python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Run production server
run-prod:
	python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# Clean up
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf data/vector_store/
	rm -rf logs/*.log

# Linting (if tools are installed)
lint:
	@echo "Running basic Python syntax checks..."
	python -m py_compile app/*.py
	python -m py_compile app/services/*.py
	python -m py_compile config/*.py
	python -m py_compile tests/*.py

# Format code (if tools are installed)
format:
	@echo "Code formatting would require additional tools (black, isort)"
	@echo "For now, please ensure proper indentation and style"

# Development setup
dev-setup: install setup-env
	@echo "Development environment setup complete!"
	@echo "Next steps:"
	@echo "1. Edit .env file to add your OpenAI API key"
	@echo "2. Run 'make test' to verify everything works"
	@echo "3. Run 'make run' to start the development server"
