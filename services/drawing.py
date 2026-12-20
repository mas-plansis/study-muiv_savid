"""Редактируем отдельные штрихи, не меняя исходный график."""

from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Self

from PIL import Image, ImageChops, ImageDraw

import config

Point = tuple[int, int]
Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class Frame:
    """Различаем область данных и поля с заголовком и подписями."""

    size: Point
    plot: Box

    def project(self, box: Box, target: Self) -> Box:
        """Масштабируем каждое поле отдельно, сохраняя привязку к осям."""

        def coordinate(value: int, axis: int) -> int:
            old = (0, self.plot[axis], self.plot[axis + 2], self.size[axis])
            new = (0, target.plot[axis], target.plot[axis + 2], target.size[axis])
            for index in range(1, 4):
                if value <= old[index] and old[index] > old[index - 1]:
                    fraction = (value - old[index - 1]) / (old[index] - old[index - 1])
                    return round(new[index - 1] + fraction * (new[index] - new[index - 1]))
            return new[-1]

        left = min(target.size[0] - 1, coordinate(box[0], 0))
        top = min(target.size[1] - 1, coordinate(box[1], 1))
        return left, top, max(left + 1, coordinate(box[2], 0)), max(top + 1, coordinate(box[3], 1))


@dataclass(frozen=True)
class Stroke:
    """Храним видимую часть штриха и исходные данные для изменения масштаба."""

    # В истории неизменённые штрихи разделяют один и тот же фрагмент изображения.
    box: Box
    pixels: Image.Image
    source: tuple[Box, Image.Image, Frame] | None = field(default=None, compare=False, repr=False)

    @classmethod
    def crop(cls, image: Image.Image) -> Self | None:
        """Отсекаем прозрачные поля вокруг штриха."""
        box = image.getbbox()
        return cls(box, image.crop(box)) if box else None

    def rescale(self, old_frame: Frame, frame: Frame) -> Self:
        """Масштабируем исходный штрих без накопления округлений при перетаскивании окна."""
        source = self.source or (self.box, self.pixels, old_frame)
        box, pixels, original = source
        return Stroke(box, pixels).fit(original.project(box, frame), source=source)

    def fit(self, box: Box, *, source: tuple[Box, Image.Image, Frame] | None = None) -> Self:
        """Вписываем пометку в заданную рамку."""
        left, top, right, bottom = box
        size = (right - left, bottom - top)
        pixels = self.pixels
        if size != pixels.size:
            pixels = pixels.resize(size, Image.Resampling.BICUBIC)
            if not pixels.getbbox():
                pixels = self.pixels.resize(size, Image.Resampling.BOX)
        return Stroke(box, pixels, source)

    def hit(self, point: Point) -> bool:
        """Проверяем попадание в непрозрачный пиксель."""
        x, y = point
        left, top, right, bottom = self.box
        return (
            left <= x < right
            and top <= y < bottom
            and self.pixels.getpixel((x - left, y - top))[3] > 0
        )

    def erase(self, mask: Image.Image) -> Self | None:
        """Удаляем покрытые маской пиксели и уточняем границы пометки."""
        area = mask.crop(self.box)
        if not area.getbbox():
            return self
        alpha = self.pixels.getchannel("A")
        remaining = ImageChops.multiply(alpha, ImageChops.invert(area))
        if remaining == alpha:
            return self
        bounds = remaining.getbbox()
        if not bounds:
            return None
        pixels = self.pixels.crop(bounds)
        pixels.putalpha(remaining.crop(bounds))
        return Stroke(
            tuple(value + self.box[index % 2] for index, value in enumerate(bounds)), pixels
        )


@dataclass(frozen=True)
class Snapshot:
    """Храним только фрагменты штрихов, без полноразмерного холста."""

    frame: Frame
    strokes: tuple[Stroke, ...]
    history: tuple[tuple[Stroke, ...], ...]
    future: tuple[tuple[Stroke, ...], ...]


class Drawing:
    """Редактируем слой штрихов и храним ограниченную историю действий."""

    @staticmethod
    def brush_box(point: tuple[int, int], thickness: float | Decimal) -> tuple[int, int, int, int]:
        """Вычисляем границы отпечатка с учётом частичного покрытия крайних пикселей."""
        whole = int(thickness)
        side = whole + int(round(255 * (thickness - whole)) > 0)
        left = point[0] - whole // 2
        top = point[1] - whole // 2
        return left, top, left + side, top + side

    def __init__(self, size: Point, plot: Box | None = None, saved: Snapshot | None = None) -> None:
        self.frame = saved.frame if saved else Frame(size, plot or (0, 0, *size))
        self.history = deque(saved.history if saved else (), maxlen=config.UNDO_LIMIT)
        self.future = deque(saved.future if saved else (), maxlen=config.UNDO_LIMIT)
        self.strokes = saved.strokes if saved else ()
        self.selected = None
        self.drag = None
        self.mask = None
        self.last_point = None
        if self.frame == Frame(size, plot or (0, 0, *size)):
            self.render(size)
        else:
            self.resize(size, plot)

    def snapshot(self) -> Snapshot:
        """Запоминаем пометки уходящего графика после завершения жеста."""
        return Snapshot(self.frame, self.strokes, tuple(self.history), tuple(self.future))

    @property
    def active(self) -> bool:
        """Проверяем, продолжается ли редактирование мышью."""
        return self.mask is not None or self.drag is not None

    @property
    def selection(self) -> Box | None:
        """Возвращаем рамку выбранного штриха."""
        if self.selected is not None:
            return self.strokes[self.selected].box

    def render(self, size: Point | None = None) -> None:
        """Собираем слой в исходном порядке наложения штрихов."""
        self.marks = Image.new("RGBA", size or self.marks.size)
        for stroke in self.strokes:
            self.marks.alpha_composite(stroke.pixels, stroke.box[:2])

    def resize(self, size: Point, plot: Box | None = None) -> None:
        """Меняем размер холста вместе с историей действий."""
        frame = Frame(size, plot or (0, 0, *size))
        if self.frame == frame:
            return
        if self.drag:
            self.finish()
        old_frame, self.frame = self.frame, frame

        def scale(strokes: tuple[Stroke, ...]) -> tuple[Stroke, ...]:
            return tuple(stroke.rescale(old_frame, frame) for stroke in strokes)

        self.strokes = scale(self.strokes)
        for stack in (self.history, self.future):
            for index, snapshot in enumerate(stack):
                stack[index] = scale(snapshot)
        self.render(size)
        if self.mask is not None:
            self.last_point = None
            self.mask = self.mask.resize(size, Image.Resampling.NEAREST)
            self.base = self.marks
            self.preview()

    def contains(self, point: Point) -> bool:
        """Проверяем границы холста."""
        x, y = point
        return 0 <= x < self.marks.width and 0 <= y < self.marks.height

    def start(self, point: Point, color: str | None, thickness: float | Decimal) -> bool:
        """Начинаем штрих. Отсутствие цвета означает стирание."""
        if self.active or not self.contains(point):
            return False
        self.selected = None
        self.base = self.marks
        self.mask = Image.new("L", self.marks.size)
        self.color = color
        self.thickness = thickness
        whole = int(thickness)
        alpha = round(255 * (thickness - whole))
        self.edge = None
        if alpha:
            self.edge = Image.new("L", (whole + 1,) * 2, alpha)
            self.edge.paste(255, (0, 0, whole, whole))
            self.edge.putpixel((whole, whole), round(alpha**2 / 255))
        return self.move(point)

    def preview(self) -> None:
        """Показываем незавершённый штрих поверх предыдущих пометок."""
        if self.color is None:
            self.marks = self.base.copy()
            self.marks.putalpha(
                ImageChops.multiply(self.base.getchannel("A"), ImageChops.invert(self.mask))
            )
        else:
            self.ink = Image.new("RGBA", self.mask.size, self.color)
            self.ink.putalpha(self.mask)
            self.marks = Image.alpha_composite(self.base, self.ink)

    def move(self, point: Point) -> bool:
        """Заполняем промежутки между соседними событиями мыши."""
        if self.drag:
            return self.transform(point)
        if self.mask is None:
            return False
        if not self.contains(point):
            self.last_point = None
            return False
        start_x, start_y = self.last_point or point
        end_x, end_y = point
        delta_x, delta_y = end_x - start_x, end_y - start_y
        steps = max(abs(delta_x), abs(delta_y), 1)
        brush = ImageDraw.Draw(self.mask)
        for step in range(1, steps + 1):
            center = (
                start_x + round(delta_x * step / steps),
                start_y + round(delta_y * step / steps),
            )
            area = self.brush_box(center, self.thickness)
            left, top, right, bottom = area
            if self.edge is None:
                brush.rectangle((left, top, right - 1, bottom - 1), fill=255)
            else:
                self.mask.paste(ImageChops.lighter(self.mask.crop(area), self.edge), (left, top))
        self.last_point = point
        self.preview()
        return True

    def select(self, point: Point, corner: str | None = None) -> bool:
        """Выбираем верхний штрих или маркер рамки."""
        if self.active:
            return False
        if corner is None:
            self.selected = next(
                (
                    index
                    for index in reversed(range(len(self.strokes)))
                    if self.strokes[index].hit(point)
                ),
                None,
            )
        if self.selected is None:
            return False
        self.drag = (point, corner, self.strokes)
        return True

    def transform(self, point: Point) -> bool:
        """Переносим или растягиваем выбранную пометку в пределах холста."""
        # Каждое движение пересчитываем из начального положения, без накопления искажений.
        origin, corner, original = self.drag
        stroke = original[self.selected]
        left, top, right, bottom = stroke.box
        delta_x, delta_y = point[0] - origin[0], point[1] - origin[1]
        width, height = self.marks.size
        if corner is None:
            delta_x = max(-left, min(delta_x, width - right))
            delta_y = max(-top, min(delta_y, height - bottom))
            box = (left + delta_x, top + delta_y, right + delta_x, bottom + delta_y)
        else:
            if "w" in corner:
                left = max(0, min(left + delta_x, right - 1))
            else:
                right = min(width, max(right + delta_x, left + 1))
            if "n" in corner:
                top = max(0, min(top + delta_y, bottom - 1))
            else:
                bottom = min(height, max(bottom + delta_y, top + 1))
            box = (left, top, right, bottom)
        if box == self.selection:
            return False
        updated = list(original)
        updated[self.selected] = stroke if box == stroke.box else stroke.fit(box)
        self.strokes = tuple(updated)
        self.render()
        return True

    def remember(self, previous: tuple[Stroke, ...]) -> None:
        """Записываем только изменения, чтобы пустой жест не сбрасывал повтор."""
        if previous != self.strokes:
            self.history.append(previous)
            self.future.clear()

    def finish(self) -> None:
        """Завершаем жест как одно действие."""
        if self.drag:
            self.remember(self.drag[2])
            self.drag = None
        elif self.mask is not None:
            previous = self.strokes
            if self.color is None:
                self.strokes = tuple(
                    part for stroke in previous if (part := stroke.erase(self.mask))
                )
                self.render()
            else:
                stroke = Stroke.crop(self.ink)
                if stroke:
                    self.strokes += (stroke,)
                self.ink = None
            self.remember(previous)
            self.base = self.mask = self.last_point = None

    def delete(self) -> bool:
        """Удаляем выделенную пометку."""
        if self.active or self.selected is None:
            return False
        previous = self.strokes
        self.strokes = previous[: self.selected] + previous[self.selected + 1 :]
        self.selected = None
        self.remember(previous)
        self.render()
        return True

    @property
    def can_undo(self) -> bool:
        """Проверяем доступность отмены."""
        return not self.active and bool(self.history)

    @property
    def can_redo(self) -> bool:
        """Проверяем доступность повтора."""
        return not self.active and bool(self.future)

    def restore(self, source: deque, target: deque) -> bool:
        """Переносим состояние между стеками отмены и повтора."""
        if self.active or not source:
            return False
        target.append(self.strokes)
        self.strokes = source.pop()
        self.selected = None
        self.render()
        return True

    def undo(self) -> bool:
        """Возвращаем состояние перед последним действием."""
        return self.restore(self.history, self.future)

    def redo(self) -> bool:
        """Повторяем отменённое действие."""
        return self.restore(self.future, self.history)
