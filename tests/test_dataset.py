"""Проверяем загрузку CSV на небольших таблицах без данных покупателей."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import dataset

PROJECT_DIRECTORY = Path(__file__).resolve().parents[1]


HEADER = (
    "customer,sales,order_date,order_status,order_quantity,discount,"
    "discount_value,product_category,product_sub_category"
)


def order(customer="Buyer", sales="100", date="2026-01-15"):
    return f"{customer},{sales},{date},Pending,2,0.2,20,Office,Paper\n"


class DatasetTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.directory = Path(temporary_directory.name)
        for file_name in ("dataset.py", "datatest.py", "config.py", "schema.py"):
            shutil.copy(PROJECT_DIRECTORY / file_name, self.directory)
        self.data_file = self.directory / "dataset.csv"
        self.report_file = self.directory / "output" / "report.txt"

    def run_module(self, csv_text, script="dataset.py"):
        self.data_file.write_text(csv_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-X", "utf8", "-B", script],
            cwd=self.directory,
            capture_output=True,
            check=False,
        )

    def test_silent_import(self):
        self.data_file.write_text(HEADER + "\n" + order(), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-B", "-c", "import dataset; assert dataset.df.shape == (1, 9)"],
            cwd=self.directory,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertFalse(self.report_file.parent.exists())
        self.assertFalse((self.directory / "report.txt").exists())

    def test_datatest_import(self):
        self.data_file.write_text(HEADER + "\n" + order(), encoding="utf-8")
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                (
                    "import datatest, dataset; assert datatest.df.shape == (1, 9); "
                    "assert datatest.df is dataset.df; dataset.refresh_dataset(); "
                    "assert datatest.df is dataset.df"
                ),
            ],
            cwd=self.directory,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr, b"")
        self.assertFalse(self.report_file.parent.exists())

    def test_datatest_report(self):
        csv_text = HEADER + "\n" + order()
        original = self.run_module(csv_text)
        self.assertEqual(original.returncode, 0, original.stderr)
        expected = self.report_file.read_bytes()
        self.report_file.unlink()
        alternate = self.run_module(csv_text, "datatest.py")
        self.assertEqual(alternate.returncode, 0, alternate.stderr)
        self.assertEqual(alternate.stdout, original.stdout)
        self.assertEqual(self.report_file.read_bytes(), expected)

    def test_failed_write_preserves_report(self):
        self.data_file.write_text(HEADER + "\n" + order(), encoding="utf-8")
        self.report_file.parent.mkdir()
        self.report_file.write_bytes(b"previous")
        before = set(self.report_file.parent.iterdir())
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
        self.assertEqual(set(self.report_file.parent.iterdir()), before)

    def test_category_labels(self):
        result = self.run_module(
            HEADER + "\n" + "".join(order(label) for label in ("001", "1", "NA", "NULL", ""))
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.directory / "report.txt").exists())
        self.assertEqual(result.stdout, self.report_file.read_bytes())
        report = self.report_file.read_text(encoding="utf-8")
        categories = report.split("\nКатегориальные признаки\n")[1]
        for label in ("001", "1", "NA", "NULL"):
            self.assertRegex(categories, rf"(?m)^{label}\s+1$")
        self.assertRegex(report, r"(?m)^customer\s+1$")

    def test_invalid_numbers_preserve_report(self):
        self.report_file.parent.mkdir()
        self.report_file.write_bytes(b"previous")
        for invalid_number in ("inf", "-inf", "NaN", "True", "False"):
            with self.subTest(value=invalid_number):
                result = self.run_module(HEADER + "\n" + order(sales=invalid_number))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Строка 2", result.stderr.decode("utf-8"))
                self.assertEqual(self.report_file.read_bytes(), b"previous")

    def test_multiline_record(self):
        result = self.run_module(HEADER + "\n" + order('"first\nsecond"') + order(sales="bad"))
        self.assertIn("Строка 4", result.stderr.decode("utf-8"))

    def test_missing_columns_preserve_report(self):
        self.report_file.parent.mkdir()
        self.report_file.write_bytes(b"previous")
        header = HEADER.replace("sales", "total").replace("customer", "buyer")
        result = self.run_module(header + "\n" + order())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "Не хватает обязательных столбцов: «Покупатель», «Сумма продаж».",
            result.stderr.decode(),
        )
        self.assertEqual(self.report_file.read_bytes(), b"previous")

    def test_index_and_extra_column(self):
        result = self.run_module(",extra," + HEADER + "\n10,abc," + order())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Таблица признаков: (1, 10)", result.stdout.decode())
        self.assertIn("extra", result.stdout.decode())

    def test_strict_dates_and_null_bytes(self) -> None:
        for record in (order(date="2025-2-2"), order(customer="A\x00B"), order(sales="5\x00bad")):
            with self.subTest(record=record):
                self.data_file.write_text(HEADER + "\n" + record, encoding="utf-8")
                with self.assertRaisesRegex(dataset.DatasetError, "Строка 2"):
                    dataset.load_dataset(self.data_file)

    def test_statistics_ignore_missing_values(self) -> None:
        records = order("A", "2") + order("B", "") + order("A", "4")
        self.data_file.write_text(HEADER + "\n" + records, encoding="utf-8")
        table = dataset.load_dataset(self.data_file)
        self.assertEqual(table.sales.isna().sum(), 1)
        report = dataset.build_report(table)
        self.assertIn("sales\t3.00\t3.00\t1.41", report)
        self.assertRegex(report, r"(?m)^A\s+2$")

    def test_invalid_date(self):
        result = self.run_module(HEADER + "\n" + order(date="2026-02-30"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "Строка 2. В столбце «Дата заказа» ожидается дата в формате ГГГГ-ММ-ДД.",
            result.stderr.decode(),
        )

    def test_invalid_headers(self):
        for header in ("", ",,", "sales,sales", "sales, sales", "sales;customer"):
            with self.subTest(header=header):
                result = self.run_module(header + "\n1,2\n")
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.report_file.exists())


if __name__ == "__main__":
    unittest.main()
