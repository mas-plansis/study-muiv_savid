"""Отображаем график и обрабатываем изменение размеров холста."""

import tkinter

from PIL import ImageTk

from . import styles


class ChartCanvas(tkinter.Canvas):
    def __init__(self, parent, on_resize):
        super().__init__(parent, bg=styles.BACKGROUND, highlightthickness=0)
        self.on_resize = on_resize
        self.current_image = None
        self.graph_photo = None
        self.image_item = self.create_image(0, 0, anchor="nw")
        self.notice = self.create_text(0, 0, font=styles.NOTICE_FONT, fill=styles.NOTICE_COLOR)
        self.bind("<Configure>", self.resize_chart)

    def resize_chart(self, event):
        """Перестраиваем график при изменении ширины или высоты холста."""
        if event.width < 2 or event.height < 2:
            return
        if self.current_image is not None and self.current_image.size == (
            event.width,
            event.height,
        ):
            return
        self.on_resize()

    def show_image(self, image):
        """Обновляем изображение или сообщаем об отсутствии пар значений."""
        self.current_image = image
        self.itemconfigure(self.notice, text="")
        if image is None:
            self.graph_photo = None
            self.itemconfigure(self.image_item, image="")
            self.coords(self.notice, self.winfo_width() / 2, self.winfo_height() / 2)
            self.itemconfigure(self.notice, text="Нет полных пар значений для этих осей")
            return
        self.graph_photo = ImageTk.PhotoImage(image, master=self)
        self.itemconfigure(self.image_item, image=self.graph_photo)
