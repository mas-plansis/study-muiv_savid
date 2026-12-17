"""Проверяем загрузку CSV на небольших таблицах без данных покупателей."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

PROJECT_DIRECTORY = Path(__file__).resolve().parents[1]


class DatasetTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.directory = Path(temporary_directory.name)
        for file_name in ("dataset.py", "config.py", "schema.py"):
            shutil.copy(PROJECT_DIRECTORY / file_name, self.directory)
        self.data_file = self.directory / "dataset.csv"
        self.report_file = self.directory / "report.txt"

    def run_module(self, csv_text):
        self.data_file.write_text(csv_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-X", "utf8", "-B", "dataset.py"],
            cwd=self.directory,
            capture_output=True,
            check=False,
        )

    def test_silent_import(self):
        self.data_file.write_text("sales,discount\n100,0.2\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-B", "-c", "import dataset; assert dataset.df.shape == (1, 2)"],
            cwd=self.directory,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertFalse(self.report_file.exists())

    def test_failed_write_preserves_report(self):
        self.data_file.write_text("sales\n100\n", encoding="utf-8")
        self.report_file.write_bytes(b"previous")
        before = set(self.directory.iterdir())
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                "import config, dataset; config.REPORT_ENCODING = 'ascii'; dataset.main()",
            ],
            cwd=self.directory,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"UnicodeEncodeError", result.stderr)
        self.assertEqual(self.report_file.read_bytes(), b"previous")
        self.assertEqual(set(self.directory.iterdir()), before)

    def test_category_labels(self):
        result = self.run_module("customer,sales\n001,1\n1,2\nNA,3\nNULL,4\n,5\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, self.report_file.read_bytes())
        report = self.report_file.read_text(encoding="utf-8")
        categories = report.split("\nКатегориальные признаки\n")[1]
        for label in ("001", "1", "NA", "NULL"):
            self.assertRegex(categories, rf"(?m)^{label}\s+1$")
        self.assertRegex(report, r"(?m)^customer\s+1$")

    def test_invalid_numbers_preserve_report(self):
        self.report_file.write_bytes(b"previous")
        for invalid_number in ("inf", "-inf", "NaN", "True", "False"):
            with self.subTest(value=invalid_number):
                result = self.run_module(f"sales\n{invalid_number}\n")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Строка 2", result.stderr.decode("utf-8"))
                self.assertEqual(self.report_file.read_bytes(), b"previous")

    def test_multiline_record(self):
        result = self.run_module('customer,sales\n"first\nsecond",1\nthird,bad\n')
        self.assertIn("Строка 4", result.stderr.decode("utf-8"))

    def test_invalid_headers(self):
        for header in ("", ",,", "sales,sales", "sales, sales", "sales;customer"):
            with self.subTest(header=header):
                result = self.run_module(header + "\n1,2\n")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.report_file.exists())


if __name__ == "__main__":
    unittest.main()
