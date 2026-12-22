# САВИД

## Окружение разработки

- Python 3.13.7 согласно [.python-version](.python-version).
- Tkinter и графическая сессия для приложения и тестов интерфейса. На macOS проверен Tk 9.0, в контейнерах Linux и Wine используется Tk 8.6.
- Для команд `make` нужны GNU Make и POSIX-совместимая оболочка. Для `make help` также нужен `awk`. В PowerShell используйте команды Python из столбца «Без Make».
- Docker с Compose для контейнерных тестов.

```bash
git clone --branch develop https://github.com/mas-plansis/study-muiv_savid.git
cd study-muiv_savid
```

Выполняйте команды из корня проекта, где находится [Makefile](Makefile).

### Виртуальное окружение

**macOS и Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Установка и проверка зависимостей

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m tkinter
```

Последняя команда открывает тестовое окно Tk. Закройте его после проверки.

Для запуска из архива перейдите в каталог с `dataset.py` и установите зависимости командой `python -m pip install -r requirements.txt`. Сохраните структуру каталога `assets`. Если в Tk 8.6 недоступен resvg-py, программа использует значки из `assets/png`. Без PyObjC на macOS или pystray на других платформах дополнительный значок в системной панели не создаётся.

Если в виртуальном окружении отсутствует `_tkinter`, проверьте, что выбранная сборка Python включает Tk. В macOS при использовании Homebrew пакет `python-tk` должен соответствовать версии Python. Для проекта подойдёт Python 3.13.7 со встроенной поддержкой Tk.

Вместо первой команды можно выполнить `make install`. Файл [requirements-dev.txt](requirements-dev.txt) включает зависимости приложения из [requirements.txt](requirements.txt) и Ruff.

## Структура проекта

| Файлы и каталоги | Назначение |
| --- | --- |
| [dataset.py](dataset.py) | Загрузка CSV и формирование отчёта |
| [datatest.py](datatest.py) | Запуск того же модуля под вторым именем из задания 1 |
| [data_scatter.py](data_scatter.py), [data_visual.py](data_visual.py) | Базовое окно с точечным графиком и его расширение с автоматическим выбором диаграммы |
| [data_draw.py](data_draw.py) | Рисование поверх графиков и экспорт с пометками |
| [charts/](charts/) | Построение и оформление графиков |
| [components/](components/) | Повторно используемые элементы интерфейса |
| [styles/](styles/), [assets/](assets/) | Размеры, тема, значки и логотип |
| [services/](services/) | Слой пометок и экспорт графиков в PNG |
| [config.py](config.py), [schema.py](schema.py) | Настройки приложения и схема исходных данных |
| [tools/check_names.py](tools/check_names.py) | Проверка имён в исходниках и тестах |
| [tests/](tests/) | Тесты, Dockerfile и сценарии запуска в контейнерах |
| [doc/](doc/) | Исходники схем draw.io |
| `output/` | Статистический отчёт и графики PNG. Каталог создаётся автоматически и исключён из Git |
| [Makefile](Makefile), [pyproject.toml](pyproject.toml), [compose.yaml](compose.yaml) | Команды разработки, правила Ruff и конфигурация тестовых сред |

## Исходные данные

Поместите `dataset.csv` рядом с [config.py](config.py). Git игнорирует этот файл, поэтому после клонирования его нужно добавить вручную.

Сохраните CSV в UTF-8 с BOM или без него. Разделяйте поля запятыми, а дробную часть числа отделяйте точкой. Даты в `order_date` записываются в формате `YYYY-MM-DD`. Пустые поля считаются пропусками.

Заголовок без индекса

```csv
order_status,customer,order_date,order_quantity,sales,discount,discount_value,product_category,product_sub_category
```

Допускается первый столбец без заголовка с уникальными непустыми индексами. Типы полей заданы в [schema.py](schema.py).

## Запуск

```bash
make run
```

Список команд доступен через `make help`. Makefile ищет Python в `.venv`, затем в `PATH`. Чтобы выбрать другой интерпретатор, выполните `make PYTHON=/path/to/python run`.

По умолчанию команда `make run` запускает `data_draw.py`. Команда `make` без аргументов выводит справку.

| Команда | Без Make |
| --- | --- |
| `make run dataset` | `python dataset.py` или `python datatest.py` |
| `make run scatter` | `python data_scatter.py` |
| `make run visual` | `python data_visual.py` |
| `make run draw` | `python data_draw.py` |

Если на круговой диаграмме видна только часть легенды, нажмите «Все категории» справа от заголовка оси X. В открывшемся списке указаны числа записей для каждой категории.

### Выходные файлы

При первом сохранении приложение создаёт каталог `output/` в корне проекта. Git игнорирует его содержимое.

- `make run dataset` выводит статистику в консоль и заменяет `output/report.txt` в кодировке UTF-8.
- Графики сохраняются в `output/graphHH_MM_SS.png` по местному времени. При совпадении имён приложение запрашивает подтверждение замены.

## Проверка кода

- `make lint` запускает Ruff и проверяет имена в коде и тестах.
- `make check` выполняет `make lint` и проверяет форматирование без изменения исходников.
- `make format` сортирует импорты и форматирует файлы на месте.

Для проверки без Make выполните команды в активном окружении.

```bash
python -m ruff check .
python tools/check_names.py
python -m ruff format --check .
```

## Тесты

Тесты загрузчика CSV используют временные файлы и запускаются без `dataset.csv`.

```bash
python -m unittest discover -s tests -p "test_dataset.py" -v
```

Для отдельной проверки рисования в графической сессии с контрольным файлом выполните

```bash
python -m unittest discover -s tests -p "test_draw.py" -v
```

Для полного набора нужен контрольный `dataset.csv` с 2 750 строками данных и 9 признаками. Для локального запуска откройте терминал в графической сессии.

| Среда | Команда | Без Make |
| --- | --- | --- |
| Локальная | `make test` | `python -m unittest discover -s tests -v` |
| Linux с Xvfb и Openbox | `make test-linux` | `docker compose run --rm --build linux` |
| Windows-сборка Python под Wine на Linux amd64 | `make test-wine` | `docker compose run --rm -T --build wine` |

### Настройка контейнеров

В [compose.yaml](compose.yaml) описаны две среды для запуска тестов. Проверьте конфигурацию из корня проекта.

```bash
docker compose version
docker compose --profile wine config --services
```

Вторая команда должна вывести `linux` и `wine`. При явном запуске сервиса `wine` через `make test-wine` профиль включается автоматически.

| Сервис | Сборка образа | Параметры запуска |
| --- | --- | --- |
| `linux` | [tests/Dockerfile](tests/Dockerfile) | [run-linux.sh](tests/run-linux.sh) включает проверки X11 через `SAVID_X11_TEST=1` |
| `wine` | [tests/Wine.Dockerfile](tests/Wine.Dockerfile) | [run-wine.sh](tests/run-wine.sh) запускает Windows-версию Python под Wine с лимитом 240 секунд на тесты |

- Оба сценария используют Xvfb и Openbox. Разрешение виртуального экрана задаётся параметром `-screen 0 1600x1000x24` в сценариях запуска.
- Для `wine` нужна поддержка `linux/amd64`. На ARM потребуется эмуляция этой архитектуры.
- Compose подключает корень проекта к `/workspace/dev` только для чтения. Поместите контрольный `dataset.csv` в корень проекта на хосте. Изменения исходников и данных видны при следующем запуске без пересборки.
- После изменения `requirements.txt` или Dockerfile пересоберите соответствующий образ. Обе команды Make для контейнеров уже включают `--build`. Для загрузки зависимостей при сборке нужен доступ к сети. Во время тестов сеть отключена.
- Параметр `--rm` удаляет контейнер после завершения тестов. Вывод тестов остаётся в терминале.
