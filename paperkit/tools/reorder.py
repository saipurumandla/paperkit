from typing import List

from pypdf import PdfWriter

from paperkit.tools.common import check_output, open_pdf, parse_pages, save


def parse_order(text: str, total: int) -> List[int]:
    order = []
    for part in text.split(','):
        order += sorted(parse_pages(part, total))
    missing = set(range(1, total + 1)) - set(order)
    if missing:
        raise ValueError(f'page {min(missing)} is missing in the new order')
    if len(order) > total:
        raise ValueError('every page can be only once in the new order')
    return order


def reorder(name: str, output: str, order: str) -> None:
    check_output([name], output)
    reader = open_pdf(name)
    writer = PdfWriter()
    for number in parse_order(order, len(reader.pages)):
        writer.add_page(reader.pages[number - 1])
    save(writer, output)
