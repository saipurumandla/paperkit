import re
import socket

import pikepdf
from pypdf import PdfReader
from reportlab.pdfgen import canvas


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def make_pdf(path, widths):
    c = canvas.Canvas(str(path))
    for width in widths:
        c.setPageSize((width, 400))
        c.drawString(20, 200, f'width {width}')
        c.showPage()
    c.save()
    return str(path)


def widths(path):
    return [int(page.mediabox.width) for page in PdfReader(path).pages]


def secret_pages(name):
    """Looks in every stream, also in the ones no page uses."""
    found = set()
    with pikepdf.open(name) as pdf:
        streams = [thing for thing in pdf.objects if isinstance(thing, pikepdf.Stream)]
        for thing in streams:
            found.update(int(n) for n in re.findall(rb'secret (\d+)', thing.read_bytes()))
    return found
