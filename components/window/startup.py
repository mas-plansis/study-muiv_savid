"""Запускаем выбранную версию окна после проверки данных."""

import tkinter
from dataclasses import replace

import config
import dataset
from components.button import ActionButton
from components.header import configure_header
from components.toolbar.styles import SAVE_BUTTON
from styles import theme


def start_application(window, application):
    """Показываем график только после успешной проверки исходного файла."""
    if dataset.load_error is None:
        application(window, dataset.df)
        return

    window.configure(bg=theme.WINDOW_BACKGROUND)
    window.minsize(624, 288)
    header = configure_header(window, close_only=True)
    header.pack(fill="x")
    panel = tkinter.Frame(window, name="load_error", bg=theme.WINDOW_BACKGROUND, padx=32, pady=28)
    panel.pack(fill="both", expand=True)
    tkinter.Label(
        panel,
        text="Не удалось загрузить файл",
        bg=theme.WINDOW_BACKGROUND,
        fg=theme.PRIMARY_TEXT,
        font=(theme.FONT_FAMILY, -22, "bold"),
    ).pack(anchor="w")
    reason = tkinter.Label(
        panel,
        text=dataset.load_error,
        wraplength=560,
        justify="left",
        bg=theme.WINDOW_BACKGROUND,
        fg=theme.SECONDARY_TEXT,
        font=theme.BODY_FONT,
    )
    reason.pack(anchor="w", pady=16)
    tkinter.Label(
        panel,
        text=f"Исправьте или замените {config.DATA_FILE.name}, затем нажмите «Повторить».",
        wraplength=560,
        justify="left",
        bg=theme.WINDOW_BACKGROUND,
        fg=theme.PRIMARY_TEXT,
        font=theme.BODY_FONT,
    ).pack(anchor="w")

    def retry():
        dataset.refresh_dataset()
        if dataset.load_error is not None:
            reason.configure(text=dataset.load_error)
            return
        window.withdraw()
        window.unbind("<Escape>", cancel_binding)
        header.destroy()
        panel.destroy()
        application(window, dataset.df)
        window.deiconify()

    cancel_binding = window.bind("<Escape>", lambda event: window.destroy(), add="+")
    primary = replace(SAVE_BUTTON, width=136, icon="")
    secondary = replace(
        primary, normal=theme.PANEL_BACKGROUND, hover="#414247", pressed="#26272B", border="#606369"
    )
    actions = tkinter.Frame(panel, name="actions", bg=theme.WINDOW_BACKGROUND)
    actions.pack(side="bottom", anchor="e", pady=(20, 0))
    for caption, action, style in (
        ("Повторить", retry, primary),
        ("Отменить", window.destroy, secondary),
    ):
        button = ActionButton(actions, action, style)
        button.configure(bg=theme.WINDOW_BACKGROUND)
        button.create_text(
            style.width // 2,
            style.height // 2,
            text=caption,
            fill=style.text,
            font=style.font,
            tags="caption",
        )
        button.pack(side="left", padx=(0, 12) if style is primary else 0)


def launch(application):
    window = tkinter.Tk()
    window.withdraw()
    start_application(window, application)
    window.deiconify()
    window.mainloop()
