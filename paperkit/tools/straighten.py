import math
import os

import cv2
import numpy as np
import pikepdf

from paperkit.tools.common import NothingToDo, Progress, check_output, damaged, open_pdf
from paperkit.tools.look import page_image
from paperkit.tools.stamp import put_around, visible_area

MOST = 10
LEAST = 0.2
SMALLEST = 50
BIGGEST = 1700


def sharpness(ink: np.ndarray, angle: float) -> float:
    """High when the lines of text lie on the rows of the picture."""
    height, width = ink.shape
    turn = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1)
    rows = cv2.warpAffine(ink, turn, (width, height)).sum(axis=1, dtype=np.float64)
    return float(np.square(np.diff(rows)).sum())


def find_angle(image: np.ndarray) -> float:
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
    if sharpness(ink, best) < 1.35 * sharpness(ink, 0):
        return 0
    return float(best)


def turn_page(pdf: pikepdf.Pdf, page: pikepdf.Object, angle: float) -> None:
    width, height, matrix = visible_area(page)
    a, b, c, d, e, f = matrix
    x, y = a * width / 2 + c * height / 2 + e, b * width / 2 + d * height / 2 + f
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    put_around(
        pdf,
        page,
        f'q {cos:.5f} {sin:.5f} {-sin:.5f} {cos:.5f} '
        f'{x - x * cos + y * sin:.4f} {y - x * sin - y * cos:.4f} cm\n',
        '\nQ\n',
    )


def straighten(name: str, output: str, progress: Progress | None = None) -> None:
    """Turns every page so the text is level, pictures and text stay as they are."""
    check_output([name], output)
    reader = open_pdf(name)
    folder = os.path.dirname(os.path.abspath(output))
    changed = 0
    try:
        pdf = pikepdf.open(name)
        total = len(pdf.pages)
        for number, page in enumerate(pdf.pages, 1):
            angle = find_angle(page_image(reader, name, number, folder))
            if angle:
                turn_page(pdf, page, angle)
                changed += 1
            if progress:
                progress(number, total)
        if not changed:
            raise NothingToDo('no crooked page found in this file')
        pdf.save(output, fix_metadata_version=False)
    except (pikepdf.PdfError, TypeError, AttributeError, KeyError):
        raise damaged(name)
