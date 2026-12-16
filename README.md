# САВИД - Система анализа и визуализации данных.

## Окружение разработки на macOS

Проект использует Python 3.13.7 с поддержкой Tkinter. Версия Python указана в [`.python-version`](.python-version), версии пакетов зафиксированы в [`requirements.txt`](requirements.txt).

Создайте виртуальное окружение и установите зависимости из корня проекта с помощью pyenv и pip.

```bash
pyenv install -s 3.13.7
pyenv exec python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

В новом терминале достаточно активировать окружение командой `source .venv/bin/activate`. В VS Code выберите интерпретатор `.venv/bin/python`.

### Проверка окружения

```bash
python --version
python -m pip check
python -c "import numpy, pandas, matplotlib, PIL, tkinter"
python -m tkinter
```

Ожидаемый результат — Python 3.13.7 и сообщение `No broken requirements found.`. Импорт библиотек завершается без ошибок. Последняя команда открывает тестовое окно Tkinter.
