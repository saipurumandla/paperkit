from PyPDF2 import PdfFileWriter

from paperkit.tools.common import check_output, open_pdf, parse_pages, save


def parse_order(text, total):
    order = []
    for part in text.split(','):
        order += sorted(parse_pages(part, total))
    missing = set(range(1, total + 1)) - set(order)
    if missing:
        raise ValueError(f'page {min(missing)} is missing in the new order')
    if len(order) > total:
        raise ValueError('every page can be only once in the new order')
    return order


def reorder(name, output, order):
    check_output([name], output)
    reader = open_pdf(name)
    writer = PdfFileWriter()
    for number in parse_order(order, reader.getNumPages()):
        writer.addPage(reader.getPage(number - 1))
    save(writer, output)
