from PyPDF2 import PdfFileWriter

from paperkit.tools.common import check_output, open_pdf, parse_pages, save


def remove(name: str, output: str, pages: str) -> None:
    check_output([name], output)
    reader = open_pdf(name)
    unwanted = parse_pages(pages, reader.getNumPages())
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if number not in unwanted:
            writer.addPage(page)
    if writer.getNumPages() == 0:
        raise ValueError('cant remove every page')
    save(writer, output)
