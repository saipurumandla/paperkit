import pytest
from PIL import Image
from pypdf import PdfReader

from paperkit import tools
from paperkit.tools import images


def make_image(path, size, mode='RGB', color=None, **options):
    Image.new(mode, size, color).save(str(path), **options)
    return str(path)


def sizes(path):
    return [
        (round(float(p.mediabox.width)), round(float(p.mediabox.height)))
        for p in PdfReader(path).pages
    ]


def test_every_image_gets_a_page(tmpdir):
    a = make_image(tmpdir.join('a.jpg'), (300, 600))
    b = make_image(tmpdir.join('b.png'), (150, 75), 'RGBA', (255, 0, 0, 0))
    out = str(tmpdir.join('out.pdf'))
    tools.images_to_pdf([a, b], out)
    assert sizes(out) == [(144, 288), (72, 36)]


def test_paper_follows_the_image(tmpdir):
    tall = make_image(tmpdir.join('a.jpg'), (300, 600))
    wide = make_image(tmpdir.join('b.jpg'), (3000, 600))
    out = str(tmpdir.join('out.pdf'))
    tools.images_to_pdf([tall, wide], out, 'a4')
    assert sizes(out) == [(595, 842), (842, 595)]
    tools.images_to_pdf([tall], out, 'letter')
    assert sizes(out) == [(612, 792)]


def test_unknown_paper(tmpdir):
    with pytest.raises(ValueError):
        tools.images_to_pdf([], str(tmpdir.join('out.pdf')), 'a3')


def test_transparent_is_white(tmpdir):
    name = make_image(tmpdir.join('a.png'), (5, 5), 'RGBA', (0, 0, 0, 0))
    assert images.open_image(name).getpixel((0, 0)) == (255, 255, 255)


def test_phone_photo_is_turned(tmpdir):
    # orientation 6, the smallest exif block that works
    exif = (
        b'Exif\x00\x00MM\x00*\x00\x00\x00\x08\x00\x01'
        b'\x01\x12\x00\x03\x00\x00\x00\x01\x00\x06\x00\x00\x00\x00\x00\x00'
    )
    name = make_image(tmpdir.join('a.jpg'), (40, 20), exif=exif)
    assert images.open_image(name).size == (20, 40)


def test_broken_exif_is_ignored(tmpdir):
    name = make_image(tmpdir.join('a.jpg'), (40, 20), exif=b'Exif\x00\x00garbage!!')
    assert images.open_image(name).size == (40, 20)


def test_broken_image(tmpdir):
    name = make_image(tmpdir.join('a.png'), (50, 50))
    with open(name, 'rb') as f:
        data = f.read()
    bad = tmpdir.join('bad.png')
    bad.write_binary(data[:60])
    with pytest.raises(ValueError) as e:
        tools.images_to_pdf([name, str(bad)], str(tmpdir.join('out.pdf')))
    assert 'bad.png' in str(e.value)


def test_too_many_pixels(tmpdir, monkeypatch):
    monkeypatch.setattr(images, 'MAX_PIXELS', 99)
    with pytest.raises(ValueError):
        images.open_image(make_image(tmpdir.join('a.png'), (10, 10)))
