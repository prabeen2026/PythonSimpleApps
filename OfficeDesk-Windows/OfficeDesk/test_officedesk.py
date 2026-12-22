r"""Run after setup with: .venv\Scripts\python.exe -m unittest -v"""
import unittest
import tempfile
from pathlib import Path
from docx import Document
from pptx import Presentation
from openpyxl import Workbook, load_workbook
from officedesk import calculate_cell


class OfficeDeskTests(unittest.TestCase):
    def test_formulas(self):
        sheet = Workbook().active
        sheet["A1"] = 2
        sheet["A2"] = 4
        sheet["B1"] = "=SUM(A1:A2)*2"
        sheet["B2"] = "=B1+A1"
        sheet["B3"] = "=AVERAGE(A1:A2)"
        self.assertEqual(calculate_cell(sheet, "B1"), 12)
        self.assertEqual(calculate_cell(sheet, "B2"), 14)
        self.assertEqual(calculate_cell(sheet, "B3"), 3)
        sheet["C1"] = "=C1+1"
        with self.assertRaises(ValueError):
            calculate_cell(sheet, "C1")

    def test_office_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            doc = Document()
            doc.add_paragraph("Hello")
            doc.save(folder / "sample.docx")
            self.assertEqual(Document(folder / "sample.docx").paragraphs[0].text, "Hello")
            slides = Presentation()
            slide = slides.slides.add_slide(slides.slide_layouts[1])
            slide.shapes.title.text = "Hello"
            slides.save(folder / "sample.pptx")
            self.assertEqual(Presentation(folder / "sample.pptx").slides[0].shapes.title.text, "Hello")
            book = Workbook()
            book.active["A1"] = "=1+2"
            book.save(folder / "sample.xlsx")
            self.assertEqual(load_workbook(folder / "sample.xlsx").active["A1"].value, "=1+2")


if __name__ == "__main__":
    unittest.main()
