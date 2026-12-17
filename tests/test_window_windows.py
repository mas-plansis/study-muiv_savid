"""Проверяем системную рамку и команды окна через Win32."""

import ctypes
import sys
import time
import tkinter
import unittest
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_scatter


@unittest.skipUnless(sys.platform == "win32", "Требуется Windows-сборка Python")
class WindowsWindowTests(unittest.TestCase):
    def setUp(self):
        self.window = tkinter.Tk()
        self.window.withdraw()
        self.addCleanup(self.window.destroy)
        self.application = data_scatter.ScatterApp(self.window, data_scatter.dataset.df)
        self.window.geometry("1100x690+40+40")
        self.window.deiconify()
        self.window.update()
        self.user = ctypes.windll.user32
        self.user.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
        self.user.GetAncestor.restype = wintypes.HWND
        self.handle = self.user.GetAncestor(self.window.winfo_id(), 2)
        self.assertTrue(self.handle)
        for query in (self.user.IsZoomed, self.user.IsIconic):
            query.argtypes = (wintypes.HWND,)
            query.restype = wintypes.BOOL

    def wait_for_state(self, query, expected):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            self.window.update()
            if bool(query(self.handle)) == expected:
                return
            time.sleep(0.05)
        self.fail(f"Состояние окна {query.__name__} не изменилось")

    def click(self, button):
        button.event_generate("<ButtonPress-1>", x=20, y=16)
        button.event_generate("<ButtonRelease-1>", x=20, y=16)
        self.window.update()

    def test_window_controls(self):
        """Сверяем состояние окна с ответами оконной системы."""
        self.user.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
        self.user.GetWindowLongW.restype = wintypes.LONG
        style = self.user.GetWindowLongW(self.handle, -16)
        self.assertEqual(style & 0x00400000, 0, "Остался системный заголовок")
        self.assertTrue(style & 0x00040000, "Отключена рамка изменения размера")
        self.assertEqual((self.window.winfo_width(), self.window.winfo_height()), (1100, 690))
        header = self.application.header
        self.click(header.maximize_button)
        self.wait_for_state(self.user.IsZoomed, True)
        self.click(header.maximize_button)
        self.wait_for_state(self.user.IsZoomed, False)
        self.click(header.minimize_button)
        self.wait_for_state(self.user.IsIconic, True)
        self.assertIsNotNone(self.application.tray.icon)
        self.window.deiconify()
        self.wait_for_state(self.user.IsIconic, False)
