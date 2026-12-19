"""Храним прозрачный слой пометок и ограниченную историю для отмены."""

from collections import deque

from PIL import Image, ImageChops, ImageDraw

import config


class Drawing:
    def __init__(self, size):
        self.marks = Image.new("RGBA", size)
        self.history = deque(maxlen=config.UNDO_LIMIT)
        self.active = False
        self.last_point = None

    def resize(self, size):
        if self.marks.size == size:
            return
        # Масштабирование не завершает штрих до отпускания кнопки мыши.
        self.last_point = None
        if self.active and self.edge is not None:
            self.coverage = self.coverage.resize(size, Image.Resampling.NEAREST)
            self.underlay = self.underlay.resize(size, Image.Resampling.NEAREST)
        self.marks = self.marks.resize(size, Image.Resampling.NEAREST)
        self.history = deque(
            (snapshot.resize(size, Image.Resampling.NEAREST) for snapshot in self.history),
            maxlen=self.history.maxlen,
        )

    def contains(self, point):
        horizontal, vertical = point
        return 0 <= horizontal < self.marks.width and 0 <= vertical < self.marks.height

    def start(self, point, color, thickness):
        if self.active or not self.contains(point):
            return False
        if self.history.maxlen:
            self.history.append(self.marks.copy())
        self.active = True
        self.color = color
        self.thickness = int(thickness)
        # Для дробной ширины крайний ряд и столбец покрыты лишь частично.
        alpha = round(255 * (thickness - self.thickness))
        self.edge = None
        if alpha:
            self.edge = Image.new("L", (self.thickness + 1, self.thickness + 1), alpha)
            self.edge.paste(255, (0, 0, self.thickness, self.thickness))
            self.edge.putpixel((self.thickness, self.thickness), round(alpha**2 / 255))
            self.coverage = Image.new("L", self.marks.size)
            self.underlay = self.history[-1] if self.history else self.marks.copy()
        return self.move(point)

    def move(self, point):
        if not self.active:
            return False
        if not self.contains(point):
            # При возврате на холст не соединяем разные участки через весь график.
            self.last_point = None
            return False
        start_x, start_y = self.last_point or point
        end_x, end_y = point
        delta_x, delta_y = end_x - start_x, end_y - start_y
        steps = max(abs(delta_x), abs(delta_y), 1)
        brush = ImageDraw.Draw(self.marks)
        # Заполняем промежутки между событиями мыши квадратными отпечатками.
        for step in range(1, steps + 1):
            left = start_x + round(delta_x * step / steps) - self.thickness // 2
            top = start_y + round(delta_y * step / steps) - self.thickness // 2
            right = left + self.thickness - 1
            bottom = top + self.thickness - 1
            if self.edge is None:
                brush.rectangle((left, top, right, bottom), fill=self.color)
            else:
                # На пересечениях одного штриха покрытие не суммируем.
                area = (left, top, right + 2, bottom + 2)
                mask = ImageChops.lighter(self.coverage.crop(area), self.edge)
                self.coverage.paste(mask, (left, top))
                patch = Image.new("RGBA", mask.size, self.color)
                patch.putalpha(mask)
                self.marks.paste(
                    Image.alpha_composite(self.underlay.crop(area), patch), (left, top)
                )
        self.last_point = point
        return True

    def finish(self):
        self.coverage = None
        self.underlay = None
        self.active = False
        self.last_point = None

    @property
    def can_undo(self):
        return not self.active and bool(self.history)

    def undo(self):
        if not self.can_undo:
            return False
        self.marks = self.history.pop()
        return True
