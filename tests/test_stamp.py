import re
import shutil
import subprocess

import pytest
from helpers import make_pdf
from PIL import Image, ImageChops
from pypdf import PdfReader

from paperkit import tools

needs_pdftoppm = pytest.mark.skipif(
    not shutil.which('pdftoppm'), reason='pdftoppm is not installed'
)


def picture(path):
    subprocess.check_call(['pdftoppm', '-r', '50', '-cropbox', '-singlefile', '-png', path, path])
    return Image.open(path + '.png').convert('L')


def changed_area(before, after):
    """Part of the page that the stamp covers, from 0 to 1."""
    first, second = picture(before), picture(after)
    assert first.size == second.size
    box = ImageChops.difference(first, second).getbbox()
    return [
        box[0] / first.width,
        box[1] / first.height,
        box[2] / first.width,
        box[3] / first.height,
    ]


def stamp_text(page, name='/Stamp1'):
    form = page['/Resources']['/XObject'][name].get_object()
    return bytes.fromhex(re.search(r'<(\w+)> Tj', form.get_data().decode()).group(1)).decode(
        'cp1252'
    )


def test_watermark_on_every_page(tmpdir):
    pdf, out = make_pdf(tmpdir.join('a.pdf'), [300, 500]), str(tmpdir.join('out.pdf'))
    tools.watermark(pdf, out, '  Copy for\nAnna  € ')
    pages = PdfReader(out).pages
    assert [stamp_text(page) for page in pages] == ['Copy for Anna €', 'Copy for Anna €']
    assert [page.extract_text().split('\n')[0] for page in pages] == ['width 300', 'width 500']


@needs_pdftoppm
@pytest.mark.parametrize('angle', [90, 180, 270])
def test_turned_and_cropped_page(tmpdir, angle):
    pdf, turned, cropped, out = (str(tmpdir.join(name)) for name in 'abcd')
    make_pdf(pdf, [300])
    tools.rotate(pdf, turned, angle)
    tools.crop(turned, cropped, [20, 0, 0, 40])
    tools.watermark(cropped, out, 'Draft')
    left, top, right, bottom = changed_area(cropped, out)
    assert abs(left + right - 1) < 0.1
    assert abs(top + bottom - 1) < 0.1


def test_two_times(tmpdir):
    pdf, once, twice = (str(tmpdir.join(name)) for name in 'abc')
    tools.watermark(make_pdf(pdf, [300]), once, 'first')
    tools.watermark(once, twice, 'second')
    page = PdfReader(twice).pages[0]
    assert [stamp_text(page, name) for name in ('/Stamp1', '/Stamp2')] == ['first', 'second']


@needs_pdftoppm
@pytest.mark.parametrize('angle', [0, 90])
@pytest.mark.parametrize(
    'place,column,row',
    [
        ('top left', 0, 0),
        ('top', 1, 0),
        ('top right', 2, 0),
        ('center', 1, 1),
        ('bottom left', 0, 2),
        ('bottom', 1, 2),
        ('bottom right', 2, 2),
    ],
)
def test_place(tmpdir, angle, place, column, row):
    pdf, out = make_pdf(tmpdir.join('a.pdf'), [600]), str(tmpdir.join('out.pdf'))
    if angle:
        tools.rotate(pdf, str(tmpdir.join('b.pdf')), angle)
        pdf = str(tmpdir.join('b.pdf'))
    tools.watermark(pdf, out, 'Draft', place, 100)
    left, top, right, bottom = changed_area(pdf, out)
    assert int((left + right) / 2 * 3) == column
    assert int((top + bottom) / 2 * 3) == row


@needs_pdftoppm
def test_opacity(tmpdir):
    pdf = make_pdf(tmpdir.join('a.pdf'), [600])
    darkest = []
    for opacity in (10, 50, 100):
        out = str(tmpdir.join(str(opacity)))
        tools.watermark(pdf, out, 'DRAFT', 'top', opacity)
        darkest.append(picture(out).crop((0, 0, 400, 60)).getextrema()[0])
    assert darkest[0] > 200 > darkest[1] > 100 > darkest[2]


@pytest.mark.parametrize('place,opacity', [('moon', 30), ('top', 0), ('top', 101)])
def test_wrong_place_or_opacity(tmpdir, place, opacity):
    with pytest.raises(ValueError):
        tools.watermark(
            make_pdf(tmpdir.join('a.pdf'), [300]), str(tmpdir.join('out.pdf')), 'x', place, opacity
        )


@pytest.mark.parametrize(
    'style,first,from_page,expected',
    [
        ('number', 1, 1, ['1', '2', '3']),
        ('total', 1, 2, [None, '1 / 2', '2 / 2']),
        ('page total', 9, 1, ['Page 9 of 11', 'Page 10 of 11', 'Page 11 of 11']),
    ],
)
def test_page_numbers(tmpdir, style, first, from_page, expected):
    pdf, out = make_pdf(tmpdir.join('a.pdf'), [300, 300, 300]), str(tmpdir.join('out.pdf'))
    tools.add_page_numbers(pdf, out, 'bottom', style, first, from_page)
    texts = [
        stamp_text(page) if '/XObject' in page['/Resources'] else None
        for page in PdfReader(out).pages
    ]
    assert texts == expected


@pytest.mark.parametrize(
    'place,style,first,from_page',
    [
        ('moon', 'number', 1, 1),
        ('top', 'x', 1, 1),
        ('top', 'number', -1, 1),
        ('top', 'number', 1, 0),
        ('top', 'number', 1, 2),
    ],
)
def test_wrong_page_numbers(tmpdir, place, style, first, from_page):
    with pytest.raises(ValueError):
        tools.add_page_numbers(
            make_pdf(tmpdir.join('a.pdf'), [300]),
            str(tmpdir.join('out.pdf')),
            place,
            style,
            first,
            from_page,
        )


def test_bates_numbers_go_on_in_next_file(tmpdir):
    inputs = [make_pdf(tmpdir.join('a.pdf'), [300, 300]), make_pdf(tmpdir.join('b.pdf'), [300])]
    files = tools.add_bates_numbers(inputs, str(tmpdir.join('out')), 'AB-', 99, 4)
    texts = [stamp_text(page) for name in files for page in PdfReader(name).pages]
    assert texts == ['AB-0099', 'AB-0100', 'AB-0101']


@pytest.mark.parametrize(
    'prefix,first,digits,place',
    [
        ('', 9, 1, 'top'),
        ('', -1, 4, 'top'),
        ('', 1, 0, 'top'),
        ('', 1, 4, 'moon'),
        ('я', 1, 4, 'top'),
    ],
)
def test_wrong_bates_numbers(tmpdir, prefix, first, digits, place):
    with pytest.raises(ValueError):
        tools.add_bates_numbers(
            [make_pdf(tmpdir.join('a.pdf'), [300, 300])],
            str(tmpdir.join('out')),
            prefix,
            first,
            digits,
            place,
        )


@pytest.mark.parametrize('text', ['', ' \n', 'x' * 81, 'копия'])
def test_wrong_text(tmpdir, text):
    with pytest.raises(ValueError):
        tools.watermark(make_pdf(tmpdir.join('a.pdf'), [300]), str(tmpdir.join('out.pdf')), text)


def test_damaged(tmpdir):
    with open(make_pdf(tmpdir.join('a.pdf'), [300]), 'rb') as f:
        tmpdir.join('half.pdf').write_binary(f.read(400))
    with pytest.raises(ValueError) as e:
        tools.watermark(str(tmpdir.join('half.pdf')), str(tmpdir.join('out.pdf')), 'x')
    assert 'half.pdf, the file is damaged' in str(e.value)
