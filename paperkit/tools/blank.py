import os
from typing import List, Optional

import cv2
import numpy as np

from paperkit.tools.common import Progress, check_output, open_pdf
from paperkit.tools.look import page_image
from paperkit.tools.remove import remove

DIFFERENT = 35
# one small digit is more than this
MOST_INK = 0.00001
SMALLEST = 50


def is_blank(image: np.ndarray) -> bool:
    if min(image.shape) < SMALLEST:
        return False
    edge = min(image.shape) // 25
    image = image[edge:image.shape[0] - edge, edge:image.shape[1] - edge]
    # single dots are dust on the scanner
    image = cv2.medianBlur(image, 3)
    paper = np.median(image)
    ink = np.count_nonzero(np.abs(image.astype(np.int16) - paper) > DIFFERENT)
    return ink <= MOST_INK * image.size


def drop_blank_pages(name: str, output: str, progress: Optional[Progress] = None) -> List[int]:
    """Returns the numbers of the pages that are gone."""
    check_output([name], output)
    reader = open_pdf(name)
    folder = os.path.dirname(os.path.abspath(output))
    total = reader.getNumPages()
    blank = []
    for number in range(1, total + 1):
        if is_blank(page_image(reader, name, number, folder)):
            blank.append(number)
        if progress:
            progress(number, total)
    if not blank:
        raise ValueError('no blank page found in this file')
    if len(blank) == total:
        raise ValueError('every page in this file is blank')
    remove(name, output, ','.join(str(number) for number in blank))
    return blank
