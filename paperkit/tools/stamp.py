import math
from collections.abc import Callable

import pikepdf
from reportlab.pdfbase.pdfmetrics import stringWidth

from paperkit.tools.common import check_output, damaged, open_pdf

FONT = 'Helvetica-Bold'
MARGIN = 28
# place -> column and row, from 0 to 1
PLACES = {
    'top left': (0, 1),
    'top': (0.5, 1),
    'top right': (1, 1),
    'center': (0.5, 0.5),
    'bottom left': (0, 0),
    'bottom': (0.5, 0),
    'bottom right': (1, 0),
}
Matrix = tuple[float, float, float, float, float, float]
# x1, y1, x2, y2
Box = tuple[float, float, float, float]
# page number, number of pages, width, height -> pdf drawing
Draw = Callable[[int, int, float, float], str]


def check_text(text: str) -> str:
    text = ' '.join(text.split())
    if not text:
        raise ValueError('type a text')
    if len(text) > 80:
        raise ValueError('the text can have 80 letters')
    try:
        text.encode('cp1252')
    except UnicodeEncodeError:
        raise ValueError('only latin letters work here')
    return text


def inherited(page: pikepdf.Object, name: str) -> pikepdf.Object | None:
    while name not in page and '/Parent' in page:
        page = page['/Parent']
    return page[name] if name in page else None


def visible_area(page: pikepdf.Object) -> tuple[float, float, Matrix]:
    """Size as you see it, and the matrix from there to the real page."""
    box = inherited(page, '/MediaBox')
    x1, x2 = sorted((float(box[0]), float(box[2])))
    y1, y2 = sorted((float(box[1]), float(box[3])))
    crop = inherited(page, '/CropBox')
    if crop:
        left, right = sorted((float(crop[0]), float(crop[2])))
        bottom, top = sorted((float(crop[1]), float(crop[3])))
        if max(x1, left) < min(x2, right) and max(y1, bottom) < min(y2, top):
            x1, x2, y1, y2 = max(x1, left), min(x2, right), max(y1, bottom), min(y2, top)
    turn = int(inherited(page, '/Rotate') or 0) // 90 % 4
    width, height = x2 - x1, y2 - y1
    if turn == 1:
        return height, width, (0, 1, -1, 0, x2, y1)
    if turn == 2:
        return width, height, (-1, 0, 0, -1, x2, y2)
    if turn == 3:
        return height, width, (0, -1, 1, 0, x1, y2)
    return width, height, (1, 0, 0, 1, x1, y1)


def on_page(page: pikepdf.Object, box: Box) -> Box:
    """From the page as you see it, with top left as start, to the real page."""
    _, height, (a, b, c, d, e, f) = visible_area(page)
    corners = [
        (a * x + c * y + e, b * x + d * y + f)
        for x in (box[0], box[2])
        for y in (height - box[1], height - box[3])
    ]
    xs, ys = zip(*corners)
    return min(xs), min(ys), max(xs), max(ys)


def draw_text(text: str, size: float, x: float, y: float, angle: float = 0) -> str:
    cos, sin = math.cos(angle), math.sin(angle)
    return (
        f'BT /F1 {size:.2f} Tf {cos:.4f} {sin:.4f} {-sin:.4f} {cos:.4f} {x:.2f} {y:.2f} Tm '
        f'<{text.encode("cp1252").hex()}> Tj ET'
    )


def draw_across(text: str, width: float, height: float) -> str:
    angle = math.atan2(height, width)
    size = 0.7 * math.hypot(width, height) / stringWidth(text, FONT, 1)
    size = min(size, 0.2 * min(width, height))
    # middle of the text on the middle of the page
    back, down = stringWidth(text, FONT, size) / 2, size * 0.36
    return draw_text(
        text,
        size,
        width / 2 - back * math.cos(angle) + down * math.sin(angle),
        height / 2 - back * math.sin(angle) - down * math.cos(angle),
        angle,
    )


def draw_at(text: str, place: str, size: float, width: float, height: float) -> str:
    size = min(size, (width - 2 * MARGIN) / stringWidth(text, FONT, 1))
    column, row = PLACES[place]
    x = MARGIN + (width - 2 * MARGIN - stringWidth(text, FONT, size)) * column
    y = MARGIN + (height - 2 * MARGIN - size * 0.72) * row
    return draw_text(text, size, x, y)


def put_around(pdf: pikepdf.Pdf, page: pikepdf.Object, before: str, after: str) -> None:
    old = page.Contents if '/Contents' in page else pikepdf.Array()
    page.Contents = pikepdf.Array(
        [pikepdf.Stream(pdf, before.encode())]
        + (list(old) if isinstance(old, pikepdf.Array) else [old])
        + [pikepdf.Stream(pdf, after.encode())]
    )


def place_object(
    pdf: pikepdf.Pdf, page: pikepdf.Object, thing: pikepdf.Object, matrix: Matrix
) -> None:
    if '/Resources' not in page:
        page.Resources = inherited(page, '/Resources') or pikepdf.Dictionary()
    if '/XObject' not in page.Resources:
        page.Resources.XObject = pikepdf.Dictionary()
    number = 1
    while f'/Stamp{number}' in page.Resources.XObject:
        number += 1
    page.Resources.XObject[f'/Stamp{number}'] = pdf.make_indirect(thing)
    place = ' '.join(f'{x:.4f}' for x in matrix)
    put_around(pdf, page, 'q\n', f'\nQ q {place} cm /Stamp{number} Do Q\n')


def add_to_page(
    pdf: pikepdf.Pdf,
    page: pikepdf.Object,
    drawing: str,
    matrix: Matrix,
    size: tuple[float, float],
    opacity: float,
) -> None:
    form = pikepdf.Stream(pdf, f'/G1 gs {drawing}'.encode())
    form.Type = pikepdf.Name.XObject
    form.Subtype = pikepdf.Name.Form
    form.BBox = pikepdf.Array([0, 0, size[0], size[1]])
    form.Resources = pikepdf.Dictionary(
        {
            '/Font': pikepdf.Dictionary(
                {
                    '/F1': pikepdf.Dictionary(
                        {
                            '/Type': pikepdf.Name.Font,
                            '/Subtype': pikepdf.Name.Type1,
                            '/BaseFont': pikepdf.Name('/' + FONT),
                            '/Encoding': pikepdf.Name.WinAnsiEncoding,
                        }
                    )
                }
            ),
            '/ExtGState': pikepdf.Dictionary({'/G1': pikepdf.Dictionary({'/ca': opacity})}),
        }
    )
    place_object(pdf, page, form, matrix)


def stamp(name: str, output: str, draw: Draw, opacity: float = 1) -> None:
    """Puts what draw(number, total, width, height) returns on every page."""
    check_output([name], output)
    open_pdf(name)
    try:
        pdf = pikepdf.open(name)
        for number, page in enumerate(pdf.pages, 1):
            width, height, matrix = visible_area(page)
            drawing = draw(number, len(pdf.pages), width, height)
            if drawing:
                add_to_page(pdf, page, drawing, matrix, (width, height), opacity)
        pdf.save(output, fix_metadata_version=False)
    except (pikepdf.PdfError, TypeError, AttributeError, KeyError):
        raise damaged(name)
