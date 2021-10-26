import re

import pikepdf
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
    return [int(page.mediaBox.getWidth()) for page in PdfFileReader(path).pages]


def secret_pages(name):
    """Looks in every stream, also in the ones no page uses."""
    found = set()
    with pikepdf.open(name) as pdf:
        streams = [thing for thing in pdf.objects if isinstance(thing, pikepdf.Stream)]
        for thing in streams:
            found.update(int(n) for n in re.findall(rb'secret (\d+)', thing.read_bytes()))
    return found
