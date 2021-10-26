from PyPDF2 import PdfFileWriter

from paperkit.tools.common import check_output, only_pages, open_pdf, parse_pages, save


def remove(name: str, output: str, pages: str) -> None:
    check_output([name], output)
    reader = open_pdf(name)
    total = reader.getNumPages()
    wanted = set(range(1, total + 1)) - parse_pages(pages, total)
    if not wanted:
        raise ValueError('cant remove every page')
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if number in wanted:
            writer.addPage(page)
    with only_pages(reader, wanted):
        save(writer, output)
