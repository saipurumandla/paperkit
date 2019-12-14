import math
import os

import cv2
import numpy as np
import pikepdf

from paperkit.tools.common import check_output, damaged, open_pdf, run_program
from paperkit.tools.jpg import check_size
from paperkit.tools.stamp import put_around, visible_area

DPI = 100
MOST = 10
LEAST = 0.2
SMALLEST = 50
BIGGEST = 1700


def page_image(name, number, folder):
    """Gray picture of one page."""
    root = os.path.join(folder, f'look-{number}')
    run_program(['pdftoppm', '-gray', '-singlefile', '-cropbox', '-r', str(DPI),
                 '-f', str(number), '-l', str(number), name, root], name)
    image = cv2.imread(root + '.pgm', cv2.IMREAD_GRAYSCALE)
    os.remove(root + '.pgm')
    if image is None:
        raise damaged(name)
    return image


def sharpness(ink, angle):
    """High when the lines of text lie on the rows of the picture."""
    height, width = ink.shape
    turn = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1)
    rows = cv2.warpAffine(ink, turn, (width, height)).sum(axis=1, dtype=np.float64)
    return float(np.square(np.diff(rows)).sum())


def find_angle(image):
    """Degrees to turn the page counterclockwise, 0 when not sure."""
    if min(image.shape) < SMALLEST:
        return 0
    scale = BIGGEST / max(image.shape)
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    level, ink = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    # the dark edge of a scan is not text
    edge = min(ink.shape) // 25
    ink = ink[edge:-edge, edge:-edge]
    if not 0.002 < np.count_nonzero(ink) / ink.size < 0.4:
        return 0
    angles = np.arange(-MOST, MOST + 0.5, 0.5)
    best = max(angles, key=lambda angle: sharpness(ink, angle))
    best = max(np.arange(best - 0.5, best + 0.55, 0.1), key=lambda angle: sharpness(ink, angle))
    if abs(best) < LEAST or abs(best) > MOST:
        return 0
    if sharpness(ink, best) < 1.2 * sharpness(ink, 0):
        return 0
    return float(best)


def turn_page(pdf, page, angle):
    width, height, matrix = visible_area(page)
    a, b, c, d, e, f = matrix
    x, y = a * width / 2 + c * height / 2 + e, b * width / 2 + d * height / 2 + f
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    put_around(pdf, page, f'q {cos:.5f} {sin:.5f} {-sin:.5f} {cos:.5f} '
                          f'{x - x * cos + y * sin:.4f} {y - x * sin - y * cos:.4f} cm\n', '\nQ\n')


def straighten(name, output, progress=None):
    """Turns every page so the text is level, pictures and text stay as they are."""
    check_output([name], output)
    reader = open_pdf(name)
    folder = os.path.dirname(os.path.abspath(output))
    changed = 0
    try:
        pdf = pikepdf.open(name)
        total = len(pdf.pages)
        for number, page in enumerate(pdf.pages, 1):
            check_size(reader.getPage(number - 1), number, DPI)
            angle = find_angle(page_image(name, number, folder))
            if angle:
                turn_page(pdf, page, angle)
                changed += 1
            if progress:
                progress(number, total)
        if not changed:
            raise ValueError('no crooked page found in this file')
        pdf.save(output)
    except (pikepdf.PdfError, TypeError, AttributeError, KeyError):
        raise damaged(name)
