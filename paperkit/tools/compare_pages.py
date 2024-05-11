import os
from itertools import zip_longest
from typing import NamedTuple

import cv2
import fitz
import numpy as np

from paperkit.tools.common import Progress, damaged, open_pdf

# big enough to read the page on the screen
WIDTH = 1000
MOST_HEIGHT = 3000
QUALITY = 85
# a letter that moved less than a pixel is only a bit more gray
LEAST_DIFFERENCE = 60
# changes nearer than this are one box
NEAR = 12
MARK = (0.65, 0.07, 0.05)

# left, top, width and height, as a part of the page
Box = tuple[float, float, float, float]


class PagePair(NamedTuple):
    number: int
    old: str
    new: str
    boxes: list[Box]


def draw(page: fitz.Page | None) -> np.ndarray | None:
    if page is None:
        return None
    zoom = min(WIDTH / page.rect.width, MOST_HEIGHT / page.rect.height)
    picture = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    pixels = np.frombuffer(picture.samples, np.uint8)
    return pixels.reshape(picture.height, picture.width, 3)[:, :, ::-1]


def make_equal(picture: np.ndarray, height: int, width: int) -> np.ndarray:
    return cv2.copyMakeBorder(
        picture,
        0,
        height - picture.shape[0],
        0,
        width - picture.shape[1],
        cv2.BORDER_CONSTANT,
        value=(255, 255, 255),
    )


def find_boxes(old: np.ndarray, new: np.ndarray) -> list[Box]:
    """Both pictures have the same size here."""
    gray = [
        cv2.GaussianBlur(cv2.cvtColor(one, cv2.COLOR_BGR2GRAY), (3, 3), 0) for one in (old, new)
    ]
    changed = (cv2.absdiff(*gray) > LEAST_DIFFERENCE).astype(np.uint8)
    grown = cv2.dilate(changed, np.ones((NEAR, NEAR * 2), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(grown)
    height, width = changed.shape
    return [
        (
            round(left / width, 4),
            round(top / height, 4),
            round(wide / width, 4),
            round(high / height, 4),
        )
        for left, top, wide, high, _ in stats[1:count].tolist()
    ]


def compare_pages(
    old_name: str, new_name: str, folder: str, progress: Progress | None = None
) -> tuple[list[PagePair], int]:
    """Returns the pages that look different, and how many pages there are."""
    open_pdf(old_name), open_pdf(new_name)
    os.mkdir(folder)
    pairs = []
    try:
        with fitz.open(old_name) as old, fitz.open(new_name) as new:
            total = max(len(old), len(new))
            for number, pages in enumerate(zip_longest(old, new), 1):
                pictures = [draw(page) for page in pages]
                there = [picture for picture in pictures if picture is not None]
                boxes = []
                if len(there) == 2:
                    height, width = (max(one.shape[side] for one in there) for side in (0, 1))
                    pictures = [make_equal(one, height, width) for one in there]
                    boxes = find_boxes(*pictures)
                if boxes or len(there) == 1:
                    names = []
                    for label, picture in zip(('old', 'new'), pictures):
                        names.append('' if picture is None else f'{label}-{number}.jpg')
                        if picture is not None:
                            cv2.imwrite(
                                os.path.join(folder, names[-1]),
                                picture,
                                [cv2.IMWRITE_JPEG_QUALITY, QUALITY],
                            )
                    pairs.append(PagePair(number, *names, boxes))
                if progress:
                    progress(number, total)
    except Exception:
        raise damaged(old_name)
    return pairs, total


def save_pairs(pairs: list[PagePair], folder: str, output: str) -> None:
    """One wide page for every pair, old at the left and new at the right."""
    doc = fitz.open()
    for pair in pairs:
        page = doc.new_page(width=842, height=595)
        for label, name, left in (('old', pair.old, 20), ('new', pair.new, 431)):
            page.insert_text((left, 26), f'page {pair.number}, {label}', fontsize=10)
            if not name:
                continue
            path = os.path.join(folder, name)
            place = fitz.Rect(left, 36, left + 391, 580)
            picture = fitz.Pixmap(path)
            zoom = min(place.width / picture.width, place.height / picture.height)
            width, height = picture.width * zoom, picture.height * zoom
            page.insert_image(fitz.Rect(left, 36, left + width, 36 + height), filename=path)
            page.draw_rect(
                fitz.Rect(left, 36, left + width, 36 + height), color=(0.6, 0.6, 0.6), width=0.5
            )
            for x, y, wide, high in pair.boxes:
                page.draw_rect(
                    fitz.Rect(
                        left + x * width,
                        36 + y * height,
                        left + (x + wide) * width,
                        36 + (y + high) * height,
                    ),
                    color=MARK,
                    width=1,
                )
    if not pairs:
        doc.new_page(width=842, height=595).insert_text(
            (20, 26), 'Every page looks the same.', fontsize=10
        )
    doc.save(output, deflate=True)
    doc.close()
