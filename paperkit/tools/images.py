import os
from io import BytesIO
from typing import List, Optional

from PIL import Image
from PyPDF2 import PdfFileReader, PdfFileWriter
from PyPDF2.pdf import PageObject

from paperkit.tools.common import check_output, damaged, save

PAPERS = {'a4': (595, 842), 'letter': (612, 792)}
MARGIN = 20
MAX_PIXELS = 60 * 1000 * 1000
TURNS = {3: Image.ROTATE_180, 6: Image.ROTATE_270, 8: Image.ROTATE_90}


def exif_turn(image: Image.Image) -> Optional[int]:
    # phones save the photo lying and only write orientation in exif
    try:
        return TURNS.get(image._getexif()[274])
    except Exception:
        return None


def open_image(name: str) -> Image.Image:
    """Opens a photo the right way up, without transparent parts."""
    try:
        image = Image.open(name)
        too_big = image.width * image.height > MAX_PIXELS
        if not too_big:
            image.load()
    except Exception:
        raise damaged(name)
    if too_big:
        raise ValueError(f'{os.path.basename(name)} has too many pixels')
    turn = exif_turn(image)
    if turn is not None:
        image = image.transpose(turn)
    if image.mode in ('RGBA', 'LA', 'P'):
        image = image.convert('RGBA')
        paper = Image.new('RGB', image.size, 'white')
        paper.paste(image, mask=image.split()[3])
        return paper
    return image.convert('RGB')


def put_on_paper(image_page: PageObject, paper: str) -> PageObject:
    width, height = PAPERS[paper]
    image_width = float(image_page.mediaBox.getWidth())
    image_height = float(image_page.mediaBox.getHeight())
    if image_width > image_height:
        width, height = height, width
    scale = min((width - 2 * MARGIN) / image_width, (height - 2 * MARGIN) / image_height)
    page = PageObject.createBlankPage(None, width, height)
    page.mergeScaledTranslatedPage(image_page, scale,
                                   (width - image_width * scale) / 2,
                                   (height - image_height * scale) / 2)
    return page


def images_to_pdf(inputs: List[str], output: str, paper: Optional[str] = None) -> None:
    if paper and paper not in PAPERS:
        raise ValueError('paper must be a4 or letter')
    check_output(inputs, output)
    writer = PdfFileWriter()
    for name in inputs:
        data = BytesIO()
        open_image(name).save(data, 'PDF', resolution=150, quality=90)
        page = PdfFileReader(data).getPage(0)
        writer.addPage(put_on_paper(page, paper) if paper else page)
    save(writer, output)
