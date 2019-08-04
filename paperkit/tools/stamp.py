import math

import pikepdf
from reportlab.pdfbase.pdfmetrics import stringWidth

from paperkit.tools.common import check_output, damaged, open_pdf

FONT = 'Helvetica-Bold'


def check_text(text):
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


def inherited(page, name):
    while name not in page and '/Parent' in page:
        page = page['/Parent']
    return page[name] if name in page else None


def visible_area(page):
    """Size as you see it, and the matrix from there to the real page."""
    box = inherited(page, '/CropBox') or inherited(page, '/MediaBox')
    x1, x2 = sorted((float(box[0]), float(box[2])))
    y1, y2 = sorted((float(box[1]), float(box[3])))
    turn = int(inherited(page, '/Rotate') or 0) // 90 % 4
    width, height = x2 - x1, y2 - y1
    if turn == 1:
        return height, width, (0, 1, -1, 0, x2, y1)
    if turn == 2:
        return width, height, (-1, 0, 0, -1, x2, y2)
    if turn == 3:
        return height, width, (0, -1, 1, 0, x1, y2)
    return width, height, (1, 0, 0, 1, x1, y1)


def draw_diagonal(text, width, height):
    angle = math.atan2(height, width)
    size = 0.7 * math.hypot(width, height) / stringWidth(text, FONT, 1)
    size = min(size, 0.2 * min(width, height))
    cos, sin = math.cos(angle), math.sin(angle)
    # middle of the text on the middle of the page
    back, down = stringWidth(text, FONT, size) / 2, size * 0.36
    x = width / 2 - back * cos + down * sin
    y = height / 2 - back * sin - down * cos
    return (f'BT /F1 {size:.2f} Tf {cos:.4f} {sin:.4f} {-sin:.4f} {cos:.4f} {x:.2f} {y:.2f} Tm '
            f'<{text.encode("cp1252").hex()}> Tj ET')


def add_to_page(pdf, page, drawing, matrix, size):
    form = pikepdf.Stream(pdf, drawing.encode())
    form.Type = pikepdf.Name.XObject
    form.Subtype = pikepdf.Name.Form
    form.BBox = pikepdf.Array([0, 0, size[0], size[1]])
    form.Resources = pikepdf.Dictionary({
        '/Font': pikepdf.Dictionary({'/F1': pikepdf.Dictionary({
            '/Type': pikepdf.Name.Font, '/Subtype': pikepdf.Name.Type1,
            '/BaseFont': pikepdf.Name('/' + FONT), '/Encoding': pikepdf.Name.WinAnsiEncoding})}),
        '/ExtGState': pikepdf.Dictionary({'/G1': pikepdf.Dictionary({'/ca': 0.3})}),
    })
    if '/Resources' not in page:
        page.Resources = inherited(page, '/Resources') or pikepdf.Dictionary()
    if '/XObject' not in page.Resources:
        page.Resources.XObject = pikepdf.Dictionary()
    number = 1
    while f'/Stamp{number}' in page.Resources.XObject:
        number += 1
    page.Resources.XObject[f'/Stamp{number}'] = pdf.make_indirect(form)
    old = page.Contents if '/Contents' in page else pikepdf.Array()
    before = pikepdf.Stream(pdf, b'q\n')
    place = ' '.join(f'{x:.4f}' for x in matrix)
    after = pikepdf.Stream(pdf, f'\nQ q {place} cm /Stamp{number} Do Q\n'.encode())
    page.Contents = pikepdf.Array(
        [before] + (list(old) if isinstance(old, pikepdf.Array) else [old]) + [after])


def watermark(name, output, text):
    text = check_text(text)
    check_output([name], output)
    open_pdf(name)
    try:
        pdf = pikepdf.open(name)
        for page in pdf.pages:
            width, height, matrix = visible_area(page)
            drawing = '/G1 gs 0.4 g ' + draw_diagonal(text, width, height)
            add_to_page(pdf, page, drawing, matrix, (width, height))
        pdf.save(output)
    except (pikepdf.PdfError, TypeError, AttributeError, KeyError):
        raise damaged(name)
