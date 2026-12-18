"""Формируем имя файла и сохраняем график в PNG."""

from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image

import config


def graph_path() -> Path:
    """Составляем имя графика по местному времени."""
    return config.GRAPH_DIRECTORY / datetime.now().strftime(config.GRAPH_FILENAME)


def save_png(image: Image.Image, destination: Path, *, overwrite: bool = False) -> None:
    """Записываем изображение целиком до замены файла назначения."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(dir=destination.parent, delete=False) as temporary_file:
            temporary_path = Path(temporary_file.name)
            image.save(temporary_file, format="PNG")
        if overwrite:
            temporary_path.replace(destination)
            return
        # Не заменяем файл, появившийся во время записи без подтверждения.
        destination.hardlink_to(temporary_path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
