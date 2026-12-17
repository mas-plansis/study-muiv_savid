PYTHON ?= $(firstword $(wildcard .venv/bin/python .venv/Scripts/python.exe) python)
RUFF = "$(PYTHON)" -m ruff

.DEFAULT_GOAL := help
.PHONY: help run install format check test test-linux test-wine

help: ## Показываем список команд
	@awk -F ': ## ' '/^[a-z-]+: ## / {printf "  make %-14s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

run: ## Запускаем САВИД
	@"$(PYTHON)" data_scatter.py

install: ## Устанавливаем зависимости проекта и Ruff
	@"$(PYTHON)" -m pip install -r requirements-dev.txt

format: ## Сортируем импорты и форматируем Python-код
	@$(RUFF) check --select I --fix .
	@$(RUFF) format .

check: ## Проверяем код и форматирование без изменения файлов
	@$(RUFF) check .
	@$(RUFF) format --check .

test: ## Запускаем локальные тесты
	@"$(PYTHON)" -m unittest discover -s tests -v

test-linux: ## Проверяем приложение в Linux через Docker
	@docker compose run --rm --build linux

test-wine: ## Проверяем Windows-сборку Python под Wine через Docker
	@docker compose run --rm -T --build wine
