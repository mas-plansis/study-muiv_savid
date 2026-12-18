"""Проверяем правило именования без запуска приложения."""

import unittest

from tools.check_names import violations


class NamingTests(unittest.TestCase):
    def test_short_names(self):
        for source in (
            "def chart_type(x, y): return x == y",
            "class А: pass",
            "def f(): pass",
            "for i in items: pass",
            "[item for item, k in pairs]",
            "import pandas as p",
            "self.x = 0",
            "try: pass\nexcept Exception as e: pass",
            "match value:\n    case [a, *rest]: pass",
        ):
            with self.subTest(source=source):
                self.assertTrue(list(violations(source)))

    def test_coordinates(self):
        for source in ("x, y = point", "for x, y in points: pass", "x = event.x", "y = point.y"):
            with self.subTest(source=source):
                self.assertEqual(list(violations(source)), [])
        self.assertEqual(list(violations("x = event.y")), [(1, "x")])
        self.assertEqual(list(violations("x, y = point\nx = column")), [(2, "x")])
        self.assertEqual(list(violations("if x_axis == y_axis: pass")), [])

    def test_external_coordinates_and_discarded_values(self):
        source = 'value, _ = pair\nwidget.place(x=event.x, y=event.y)\nlabel = "Ось X"'
        self.assertEqual(list(violations(source)), [])
