import os
from collections.abc import Iterable

import fitz

WIDTH = 1000
MOST_HEIGHT = 3000
QUALITY = 85


def picture_of(page: fitz.Page) -> fitz.Pixmap:
    # big enough to read the page on the screen
    zoom = min(WIDTH / page.rect.width, MOST_HEIGHT / page.rect.height)
    return page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)


def draw_pages(name: str, numbers: Iterable[int], folder: str) -> None:
    """Writes page-3.jpg and so on."""
    os.makedirs(folder, exist_ok=True)
    with fitz.open(name) as doc:
        for number in set(numbers):
            picture_of(doc[number - 1]).save(
                os.path.join(folder, f'page-{number}.jpg'), jpg_quality=QUALITY
            )
