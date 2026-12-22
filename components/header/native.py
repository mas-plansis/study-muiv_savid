"""Подключаем собственную шапку к системному окну."""

import ctypes
from ctypes.util import find_library


def configure_frame(window):
    """Сохраняем управление окном средствами операционной системы."""
    platform = window.tk.call("tk", "windowingsystem")
    if platform == "aqua":
        window.attributes("-appearance", "dark")
        window.attributes("-stylemask", ("closable", "miniaturizable", "resizable"))
        return

    def apply_frame(event):
        if event.widget is not window:
            return
        window.unbind("<Map>", binding)
        if platform == "win32":
            configure_windows_frame(window)
        if platform == "x11":
            configure_x11_frame(window)

    binding = window.bind("<Map>", apply_frame, add="+")


def configure_windows_frame(window):
    """Скрываем заголовок Windows и сохраняем рамку изменения размера."""
    from ctypes import wintypes

    user = ctypes.windll.user32
    get_ancestor = user.GetAncestor
    get_ancestor.argtypes = (wintypes.HWND, wintypes.UINT)
    get_ancestor.restype = wintypes.HWND
    root_window = get_ancestor(window.winfo_id(), 2)
    if not root_window:
        return
    style_index = -16
    # Убираем WS_DLGFRAME, сохраняя WS_BORDER и рамку изменения размера.
    dialog_frame = 0x00400000
    client_size = f"{window.winfo_width()}x{window.winfo_height()}"
    user.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    user.GetWindowLongW.restype = wintypes.LONG
    user.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LONG)
    user.SetWindowLongW.restype = wintypes.LONG
    current_style = user.GetWindowLongW(root_window, style_index)
    if not current_style:
        return
    user.SetWindowLongW(root_window, style_index, current_style & ~dialog_frame)
    user.SetWindowPos.argtypes = (
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    )
    # Обновляем рамку, сохраняя размер, положение и порядок окон.
    frame_flags = 0x0020 | 0x0001 | 0x0002 | 0x0004 | 0x0010
    user.SetWindowPos(root_window, None, 0, 0, 0, 0, frame_flags)
    # После снятия заголовка возвращаем исходный размер рабочей области.
    window.after_idle(window.geometry, client_size)


def configure_x11_frame(window):
    """Запрашиваем у X11 рамку с границами изменения размера без заголовка."""
    library = find_library("X11")
    if not library:
        return
    try:
        xlib = ctypes.CDLL(library)
    except OSError:
        return
    display_type = ctypes.c_void_p
    identifier = ctypes.c_ulong
    xlib.XOpenDisplay.argtypes = (ctypes.c_char_p,)
    xlib.XOpenDisplay.restype = display_type
    xlib.XCloseDisplay.argtypes = (display_type,)
    xlib.XFree.argtypes = (ctypes.c_void_p,)
    xlib.XQueryTree.argtypes = (
        display_type,
        identifier,
        ctypes.POINTER(identifier),
        ctypes.POINTER(identifier),
        ctypes.POINTER(ctypes.POINTER(identifier)),
        ctypes.POINTER(ctypes.c_uint),
    )
    xlib.XInternAtom.argtypes = (display_type, ctypes.c_char_p, ctypes.c_int)
    xlib.XInternAtom.restype = identifier
    xlib.XChangeProperty.argtypes = (
        display_type,
        identifier,
        identifier,
        identifier,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_int,
    )
    display = xlib.XOpenDisplay(window.winfo_screen().encode())
    if not display:
        return
    try:
        root = identifier()
        wrapper = identifier()
        children = ctypes.POINTER(identifier)()
        count = ctypes.c_uint()
        if not xlib.XQueryTree(
            display,
            window.winfo_id(),
            ctypes.byref(root),
            ctypes.byref(wrapper),
            ctypes.byref(children),
            ctypes.byref(count),
        ):
            return
        if children:
            xlib.XFree(children)
        target = wrapper.value
        if target == root.value:
            target = window.winfo_id()
        atom = xlib.XInternAtom(display, b"_MOTIF_WM_HINTS", 0)
        decorations = (identifier * 5)(2, 0, 2, 0, 0)
        xlib.XChangeProperty(display, target, atom, atom, 32, 0, decorations, 5)
    finally:
        xlib.XCloseDisplay(display)


def maximized(window):
    """Проверяем состояние развёрнутого окна."""
    if window.tk.call("tk", "windowingsystem") == "x11":
        return window.tk.getboolean(window.attributes("-zoomed"))
    return window.state() == "zoomed"


def toggle_maximize(window):
    """Разворачиваем окно или возвращаем прежний размер."""
    expanded = maximized(window)
    if window.tk.call("tk", "windowingsystem") == "x11":
        window.attributes("-zoomed", not expanded)
        return
    if expanded:
        window.state("normal")
        return
    window.state("zoomed")


def start_mac_drag(window):
    """Передаём перетаскивание исходному окну AppKit в текущей конфигурации дисплеев."""
    try:
        from AppKit import (
            NSApplication,
            NSEvent,
            NSEventTypeLeftMouseDown,
            NSMainMenuWindowLevel,
            NSScreen,
        )
    except ImportError:
        return False

    event = NSApplication.sharedApplication().currentEvent()
    if event is None or event.type() != NSEventTypeLeftMouseDown:
        return False
    target = event.window()
    if target is None or target.title() != window.title():
        return False
    # На стыке экранов macOS удерживает верх окна под строкой меню.
    # Снимаем ограничение только на время захвата шапки мышью.
    level = target.level()

    def restore_level():
        if NSEvent.pressedMouseButtons() & 1:
            window.after(20, restore_level)
            return
        target.setLevel_(level)

    if len(NSScreen.screens()) > 1 and level <= NSMainMenuWindowLevel:
        target.setLevel_(NSMainMenuWindowLevel + 1)
        window.after(20, restore_level)
    # Возвращаем управление циклу Tk до запуска системного отслеживания мыши.
    target.performSelector_withObject_afterDelay_("performWindowDragWithEvent:", event, 0)
    return True
