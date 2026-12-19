PYTHON ?= $(firstword $(wildcard .venv/bin/python .venv/Scripts/python.exe) python)
RUFF = "$(PYTHON)" -m ruff

.DEFAULT_GOAL := help
.PHONY: help run install format lint check test test-linux test-wine

help: ## Показываем список команд
	@awk -F ':[^#]*## ' '/^[a-z-]+:[^#]*## / {printf "  make %-14s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# Второе слово после run выбирает файл индивидуального задания.
PROGRAM_dataset := dataset.py
PROGRAM_scatter := data_scatter.py
PROGRAM_visual := data_visual.py
PROGRAM_draw := data_draw.py
PROGRAM := $(PROGRAM_draw)

ifeq ($(firstword $(MAKECMDGOALS)),run)
ifneq ($(words $(MAKECMDGOALS)),1)
MODE := $(word 2,$(MAKECMDGOALS))
ifneq ($(words $(MAKECMDGOALS)),2)
$(error Укажите одно задание после run)
endif
ifeq ($(filter dataset scatter visual draw,$(MODE)),)
$(error Используйте make run dataset, make run scatter, make run visual или make run draw)
endif
PROGRAM := $(PROGRAM_$(MODE))
.PHONY: $(MODE)
$(MODE):
	@:
endif
endif

run: ## Запускаем САВИД. Выбор задания: dataset, scatter, visual, draw
	@test -f "$(PROGRAM)" || { echo "Файл $(PROGRAM) ещё не создан" >&2; exit 1; }
	@"$(PYTHON)" "$(PROGRAM)"

install: ## Устанавливаем зависимости проекта и Ruff
	@"$(PYTHON)" -m pip install -r requirements-dev.txt

format: ## Сортируем импорты и форматируем Python-код
	@$(RUFF) check --select I --fix .
	@$(RUFF) format .

lint: ## Проверяем код и имена с помощью Ruff и tools/check_names.py
	@$(RUFF) check --quiet .
	@"$(PYTHON)" tools/check_names.py

check: lint ## Проверяем код и форматирование без изменения файлов
	@$(RUFF) format --check .

test: ## Запускаем локальные тесты
	@"$(PYTHON)" -m unittest discover -s tests -v

test-linux: ## Проверяем приложение в Linux через Docker
	@docker compose run --rm --build linux

test-wine: ## Проверяем Windows-сборку Python под Wine через Docker
	@docker compose run --rm -T --build wine
