from PyPDF2 import PdfFileReader
from reportlab.pdfgen import canvas


def make_pdf(path, widths):
    c = canvas.Canvas(str(path))
    for width in widths:
        c.setPageSize((width, 400))
        c.drawString(20, 200, 'width {}'.format(width))
        c.showPage()
    c.save()
    return str(path)


def widths(path):
    return [int(page.mediaBox.getWidth()) for page in PdfFileReader(str(path)).pages]
