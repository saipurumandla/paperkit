from pypdf import PdfWriter

from paperkit.tools.common import check_output, only_pages, open_pdf, parse_pages, save


def remove(name: str, output: str, pages: str) -> None:
    check_output([name], output)
    reader = open_pdf(name)
    total = len(reader.pages)
    wanted = set(range(1, total + 1)) - parse_pages(pages, total)
    if not wanted:
        raise ValueError('can not remove every page')
    writer = PdfWriter()
    with only_pages(reader, wanted):
        for number in sorted(wanted):
            writer.add_page(reader.pages[number - 1])
    save(writer, output)
