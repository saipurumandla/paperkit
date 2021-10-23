from typing import Optional

from PyPDF2 import PdfFileWriter

from paperkit.tools.common import check_output, open_pdf, parse_pages, save


def rotate(name: str, output: str, angle: int, pages: Optional[str] = None) -> None:
    if angle not in (90, 180, 270):
        raise ValueError('angle must be 90, 180 or 270')
    check_output([name], output)
    reader = open_pdf(name)
    total = reader.getNumPages()
    wanted = parse_pages(pages, total) if pages else range(1, total + 1)
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if number in wanted:
            page.rotateClockwise(angle)
        writer.addPage(page)
    save(writer, output)
