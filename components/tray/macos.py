"""Передаём запрос из строки меню macOS в цикл событий Tk."""

from Foundation import NSObject


class RestoreTarget(NSObject):
    def restore_(self, sender):
        self.request.set()
