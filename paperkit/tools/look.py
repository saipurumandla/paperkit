import os

import cv2
import numpy as np
from pypdf import PdfReader

from paperkit.tools.common import damaged, run_program
from paperkit.tools.jpg import check_size

DPI = 100


def page_image(reader: PdfReader, name: str, number: int, folder: str) -> np.ndarray:
    """Gray picture of one page."""
    check_size(reader.pages[number - 1], number, DPI)
    root = os.path.join(folder, f'look-{number}')
    run_program(
        [
            'pdftoppm',
            '-gray',
            '-singlefile',
            '-cropbox',
            '-r',
            str(DPI),
            '-f',
            str(number),
            '-l',
            str(number),
            name,
            root,
        ],
        name,
    )
    image = cv2.imread(root + '.pgm', cv2.IMREAD_GRAYSCALE)
    os.remove(root + '.pgm')
    if image is None:
        raise damaged(name)
    return image
