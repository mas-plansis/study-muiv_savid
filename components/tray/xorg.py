"""Принимаем щелчки по значку в панели X11."""

from pystray._xorg import Icon
from Xlib.X import ButtonPressMask


class XorgIcon(Icon):
    def _create_window(self):
        # В pystray 0.19.5 обработчик ButtonPress есть, но маска окна его не включает.
        window = super()._create_window()
        mask = window.get_attributes().your_event_mask
        window.change_attributes(event_mask=mask | ButtonPressMask)
        return window
