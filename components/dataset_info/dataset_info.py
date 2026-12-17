"""Показываем сведения об исходной таблице."""

import tkinter

from components.common import icon_label, label
from styles import layout, theme

from . import styles


class DatasetInfo(tkinter.Frame):
    def __init__(self, parent, filename, table):
        super().__init__(parent, bg=styles.INFORMATION_BACKGROUND)
        heading = tkinter.Frame(self, bg=self["bg"], height=layout.PANEL_HEADING_HEIGHT)
        heading.pack(fill="x")
        heading.pack_propagate(False)
        icon_label(heading, "table").pack(
            side="left", padx=(styles.FILE_ICON_PADDING, styles.FILE_NAME_GAP)
        )
        label(heading, filename, styles.FILE_NAME_FONT, theme.WHITE_TEXT).pack(
            side="left", pady=styles.FILE_NAME_PADDING
        )
        tkinter.Frame(self, height=1, bg=theme.DIVIDER_COLOR).pack(fill="x")

        details = tkinter.Frame(self, bg=self["bg"], height=layout.BOTTOM_PANEL_HEIGHT)
        details.pack(fill="x")
        row_count, column_count = table.shape
        self.show_count(details, styles.INFORMATION_PADDING, row_count, "Строк")
        self.show_count(details, styles.COLUMN_COUNT_LEFT, column_count, "Признаков")
        tkinter.Frame(details, bg=styles.COUNT_DIVIDER_COLOR).place(
            x=styles.COUNT_DIVIDER_POSITION[0],
            y=styles.COUNT_DIVIDER_POSITION[1],
            width=1,
            height=styles.COUNT_DIVIDER_HEIGHT,
        )
        tkinter.Frame(details, bg=theme.DIVIDER_COLOR).place(
            x=styles.INFORMATION_PADDING,
            y=styles.STATUS_DIVIDER_TOP,
            width=styles.STATUS_DIVIDER_WIDTH,
            height=1,
        )
        missing_count = table.isna().sum().sum()
        if missing_count:
            label(details, f"Пропусков: {missing_count}").place(
                x=styles.INFORMATION_PADDING, y=styles.STATUS_CENTER, anchor="w"
            )
            return
        icon_label(details, "complete").place(
            x=styles.STATUS_ICON_LEFT, y=styles.STATUS_CENTER, anchor="w"
        )
        label(details, "Нет пропусков").place(
            x=styles.STATUS_TEXT_LEFT, y=styles.STATUS_CENTER, anchor="w"
        )

    def show_count(self, parent, left, count, caption):
        """Выводим значение показателя над его подписью."""
        label(parent, str(count), styles.TABLE_SIZE_FONT, theme.WHITE_TEXT).place(
            x=left, y=styles.COUNT_CENTER, anchor="w"
        )
        label(parent, caption, color=theme.SECONDARY_TEXT).place(
            x=left, y=styles.CAPTION_CENTER, anchor="w"
        )
