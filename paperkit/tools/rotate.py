from typing import Optional

from pypdf import PdfWriter

from paperkit.tools.common import check_output, open_pdf, parse_pages, save


def rotate(name: str, output: str, angle: int, pages: Optional[str] = None) -> None:
    if angle not in (90, 180, 270):
        raise ValueError('angle must be 90, 180 or 270')
    check_output([name], output)
    reader = open_pdf(name)
    total = len(reader.pages)
    wanted = parse_pages(pages, total) if pages else range(1, total + 1)
    writer = PdfWriter()
    for number, page in enumerate(reader.pages, 1):
        if number in wanted:
            page.rotate(angle)
        writer.add_page(page)
    save(writer, output)
