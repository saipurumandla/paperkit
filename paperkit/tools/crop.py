from typing import List, Optional, Sequence

from PyPDF2 import PdfFileWriter
from PyPDF2.generic import RectangleObject
from PyPDF2.pdf import PageObject

from paperkit.tools.common import check_output, open_pdf, parse_pages, save

MM = 72 / 25.4
SMALLEST = 10


def crop_page(page: PageObject, margins: List[float], number: int) -> None:
    turn = (page.get('/Rotate') or 0) // 90 % 4
    # top, right, bottom, left as you see it, but the box is not turned
    top, right, bottom, left = (margins[turn:] + margins[:turn])
    x1, x2 = sorted(float(x) for x in (page.cropBox[0], page.cropBox[2]))
    y1, y2 = sorted(float(y) for y in (page.cropBox[1], page.cropBox[3]))
    x1, y1, x2, y2 = x1 + left * MM, y1 + bottom * MM, x2 - right * MM, y2 - top * MM
    if x2 - x1 < SMALLEST or y2 - y1 < SMALLEST:
        raise ValueError(f'page {number} is too small for this')
    page.cropBox = RectangleObject([x1, y1, x2, y2])


def crop(name: str, output: str, margins: Sequence[float], pages: Optional[str] = None) -> None:
    """Margins are top, right, bottom and left, in mm."""
    cuts = list(margins)
    if not all(0 <= margin < 5000 for margin in cuts):
        raise ValueError('a margin must be 0 or more')
    if not any(cuts):
        raise ValueError('say how much to cut on one side at least')
    check_output([name], output)
    reader = open_pdf(name)
    total = reader.getNumPages()
    wanted = parse_pages(pages, total) if pages else range(1, total + 1)
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if number in wanted:
            crop_page(page, cuts, number)
        writer.addPage(page)
    save(writer, output)
