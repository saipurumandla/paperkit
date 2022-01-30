import os
import tempfile
from io import BytesIO
from typing import Container, Dict, List, Set, Tuple

import fitz
import pikepdf
from PIL import Image

from paperkit.tools.common import check_output, damaged, open_pdf
from paperkit.tools.hidden import BROKEN, all_objects, clean, remove_keys
from paperkit.tools.stamp import visible_area

MM = 72 / 25.4
DPI = 200
MAX_PIXELS = 40 * 1000 * 1000
MAX_BOXES = 2000
THIN = 3
BLACK = (0, 0, 0)
# x1, y1, x2, y2
Box = Tuple[float, float, float, float]
Boxes = Dict[int, List[Box]]
# more places where the text of a page is written
COPIES = ('/Outlines', '/StructTreeRoot', '/MarkInfo', '/Threads')
VALUES = ('/V', '/DV', '/RV', '/AP', '/Opt', '/TU', '/MK')


def parse_boxes(text: str, total: int) -> Boxes:
    """Turn '1,20,30,50,8' into boxes by page, it is page, left, top, width, height in mm."""
    boxes: Boxes = {}
    parts = [part for part in text.split(';') if part.strip()]
    if not parts:
        raise ValueError('draw a box over the text first')
    if len(parts) > MAX_BOXES:
        raise ValueError(f'not more than {MAX_BOXES} boxes')
    for part in parts:
        try:
            page, left, top, width, height = part.split(',')
            number = int(page)
            x, y, w, h = [float(value) * MM for value in (left, top, width, height)]
        except ValueError:
            raise ValueError(f'cant read the box "{part}", use page,left,top,width,height')
        if not 1 <= number <= total:
            raise ValueError(f'no page {number}, the file has {total}')
        if not (0 < w < 1e5 and 0 < h < 1e5 and abs(x) < 1e5 and abs(y) < 1e5):
            raise ValueError(f'the box "{part}" has a wrong size')
        boxes.setdefault(number, []).append((x, y, x + w, y + h))
    return boxes


def on_page(page: pikepdf.Object, box: Box) -> Box:
    """From the page as you see it, with top left as start, to the real page."""
    _, height, (a, b, c, d, e, f) = visible_area(page)
    corners = [(a * x + c * y + e, b * x + d * y + f)
               for x in (box[0], box[2]) for y in (height - box[1], height - box[3])]
    xs, ys = zip(*corners)
    return min(xs), min(ys), max(xs), max(ys)


def touch(one: Box, two: Box) -> bool:
    return one[0] < two[2] and two[0] < one[2] and one[1] < two[3] and two[1] < one[3]


def is_plain(item: tuple, box: fitz.Rect) -> bool:
    """Table lines and backgrounds tell nothing about the text."""
    if item[0] == 'l':
        return abs(item[1].x - item[2].x) < 0.1 or abs(item[1].y - item[2].y) < 0.1
    if item[0] == 're':
        area = fitz.Rect(item[1]).normalize()
        return min(area.width, area.height) < THIN or not box.contains(area)
    return False


def needs_picture(page: fitz.Page, boxes: List[fitz.Rect]) -> bool:
    """Drawings and see-through images can not be cut, so the page must become a picture."""
    masked = {image[0] for image in page.get_images(full=True) if image[1]}
    for image in page.get_image_info(xrefs=True):
        if any(box.intersects(image['bbox']) for box in boxes):
            if not image['xref'] or image['xref'] in masked:
                return True
    for drawing in page.get_drawings():
        for box in boxes:
            # a straight line has no area, so it needs some width here
            if box.intersects(drawing['rect'] + (-1, -1, 1, 1)):
                if not all(is_plain(item, box) for item in drawing['items']):
                    return True
    return False


def take_picture(page: fitz.Page, boxes: List[fitz.Rect]) -> Tuple[int, int, bytes]:
    size = page.rect.width * page.rect.height
    zoom = min(DPI / 72, (MAX_PIXELS / max(1, size)) ** 0.5)
    picture = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    for box in boxes:
        picture.set_rect((box * page.rotation_matrix * fitz.Matrix(zoom, zoom)).irect, BLACK)
    data = BytesIO()
    Image.frombytes('RGB', (picture.width, picture.height), picture.samples).save(
        data, 'JPEG', quality=90)
    return picture.width, picture.height, data.getvalue()


def cut_text(source: str, output: str, boxes: Boxes,
             unsafe: Container[int]) -> Dict[int, Tuple[int, int, bytes]]:
    """Returns pictures of the pages that need one, the other pages are done."""
    pictures = {}
    with fitz.open(source) as doc:
        for number, places in boxes.items():
            page = doc[number - 1]
            areas = [fitz.Rect(box) * page.transformation_matrix for box in places]
            if number in unsafe or needs_picture(page, areas):
                pictures[number] = take_picture(page, areas)
                continue
            for area in areas:
                page.add_redact_annot(area, fill=BLACK)
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)
        doc.save(output)
    return pictures


def put_picture(pdf: pikepdf.Pdf, page: pikepdf.Object, picture: Tuple[int, int, bytes]) -> None:
    page_width, page_height, _ = visible_area(page)
    width, height, data = picture
    image = pikepdf.Stream(pdf, data)
    image.Type = pikepdf.Name.XObject
    image.Subtype = pikepdf.Name.Image
    image.Width, image.Height, image.BitsPerComponent = width, height, 8
    image.ColorSpace = pikepdf.Name.DeviceRGB
    image.Filter = pikepdf.Name.DCTDecode
    remove_keys(page, ('/BleedBox', '/TrimBox', '/ArtBox', '/Group'))
    page.MediaBox = page.CropBox = pikepdf.Array([0, 0, page_width, page_height])
    page.Rotate = 0
    page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Page=pdf.make_indirect(image)))
    page.Contents = pikepdf.Stream(
        pdf, f'q {page_width:.3f} 0 0 {page_height:.3f} 0 0 cm /Page Do Q'.encode())


def forget_note(note: pikepdf.Object) -> None:
    """Empties a comment, link or form field, a list somewhere can still have it."""
    field = note
    while '/T' not in field and '/Parent' in field:
        field = field.Parent
    remove_keys(field, VALUES)
    for key in list(note.keys()):
        del note[key]


def forget_notes(page: pikepdf.Object, boxes: List[Box], every: bool) -> None:
    if '/Annots' not in page:
        return
    gone, kept = [], []
    for note in page.Annots:
        x1, y1, x2, y2 = [float(x) for x in note.Rect] if '/Rect' in note else (0, 0, 0, 0)
        area = min(x1, x2), min(y1, y2), max(x1, x2) + 0.1, max(y1, y2) + 0.1
        hit = every or any(touch(area, box) for box in boxes)
        (gone if hit else kept).append(note)
    for note in list(kept):
        # an answer to a comment, or its window
        if any('/IRT' in note and note.IRT == other or '/Popup' in other and other.Popup == note
               for other in gone):
            gone.append(note)
            kept.remove(note)
    page.Annots = pikepdf.Array(kept)
    for note in gone:
        forget_note(note)


def forget_marks(pdf: pikepdf.Pdf, stream: pikepdf.Object) -> None:
    """Marks in a page can have its text again, for screen readers."""
    commands = []
    for operands, operator in pikepdf.parse_content_stream(stream):
        name = str(operator)
        if name in ('BDC', 'DP') and operands[0] != '/OC':
            operands = [operands[0]]
            operator = pikepdf.Operator('BMC' if name == 'BDC' else 'MP')
        commands.append((operands, operator))
    data = pikepdf.unparse_content_stream(commands)
    if isinstance(stream, pikepdf.Stream):
        stream.write(data)
    else:
        stream.Contents = pikepdf.Stream(pdf, data)


def write_clean(source: str, output: str, boxes: Boxes, unsafe: Container[int]) -> None:
    cut = output + '-cut'
    pictures = cut_text(source, cut, boxes, unsafe)
    with pikepdf.open(cut) as pdf:
        for number, places in boxes.items():
            page = pdf.pages[number - 1]
            forget_notes(page, places, number in pictures)
            if number in pictures:
                put_picture(pdf, page, pictures[number])
            else:
                forget_marks(pdf, page)
        remove_keys(pdf.Root, COPIES)
        if '/AcroForm' in pdf.Root:
            remove_keys(pdf.Root.AcroForm, ['/XFA'])
        for thing in all_objects(pdf):
            remove_keys(thing, ('/ActualText', '/Alt'))
            if '/Subtype' in thing and thing.Subtype == '/Form' and '/BBox' in thing:
                forget_marks(pdf, thing)
        clean(pdf)
        # pages can share a list of pictures, with the old ones in it
        pdf.remove_unreferenced_resources()
        pdf.save(output, fix_metadata_version=False)


def find_text(name: str, boxes: Boxes) -> Set[int]:
    """Pages that still have a letter with its middle under a box."""
    found = set()
    with fitz.open(name) as doc:
        for number, places in boxes.items():
            page = doc[number - 1]
            areas = [fitz.Rect(box) * page.transformation_matrix for box in places]
            for block in page.get_text('rawdict', flags=fitz.TEXT_PRESERVE_WHITESPACE)['blocks']:
                for letter in [c for line in block['lines'] for span in line['spans']
                               for c in span['chars'] if c['c'].strip()]:
                    x1, y1, x2, y2 = letter['bbox']
                    middle = fitz.Point((x1 + x2) / 2, (y1 + y2) / 2)
                    if any(middle in area for area in areas):
                        found.add(number)
    return found


def redact(name: str, output: str, boxes: str) -> None:
    check_output([name], output)
    places = parse_boxes(boxes, open_pdf(name).getNumPages())
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(output))) as folder:
        result = os.path.join(folder, 'result.pdf')
        try:
            with pikepdf.open(name) as pdf:
                real = {number: [on_page(pdf.pages[number - 1], box) for box in found]
                        for number, found in places.items()}
            write_clean(name, result, real, ())
            unsafe = find_text(result, real)
            if unsafe:
                write_clean(name, result, real, unsafe)
                unsafe = find_text(result, real)
        except BROKEN + (RuntimeError,):
            raise damaged(name)
        if unsafe:
            raise ValueError('some text is still there, this file can not be redacted')
        os.replace(result, output)
