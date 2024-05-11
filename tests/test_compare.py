from io import BytesIO

import pytest
from helpers import make_pdf
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate
from test_jobs import work
from test_ocr import make_scan

from paperkit import tools

LEASE = (
    'The rent is 700 euro per month. It is paid on the first day. Pets are allowed '
    'in the house when the other tenants agree. The landlord repairs the heating '
    'in one week. '
)


def make_text(path, text, size=A4):
    SimpleDocTemplate(str(path), pagesize=size).build(
        [Paragraph(text, getSampleStyleSheet()['Normal'])]
    )
    return str(path)


def make_drawing(path, *pages, size=A4):
    c = Canvas(str(path), pagesize=size)
    for squares in pages:
        for x, y in squares:
            c.rect(x, y, 40, 40, fill=1)
        c.showPage()
    c.save()
    return str(path)


def test_changed_words(tmpdir):
    old = make_text(tmpdir.join('old.pdf'), LEASE)
    new = make_text(
        tmpdir.join('new.pdf'),
        LEASE.replace('700', '750').replace('in one week', 'in one week or later'),
    )
    first, second = tools.compare_text(old, new)
    assert first.parts == [
        ('same', 'The rent is'),
        ('old', '700'),
        ('new', '750'),
        ('same', 'euro per month. It is paid on the'),
    ]
    assert [part for part in second.parts if part[0] != 'same'] == [
        ('old', 'week.'),
        ('new', 'week or later.'),
    ]


def test_other_line_breaks_are_no_change(tmpdir):
    old = make_text(tmpdir.join('old.pdf'), LEASE * 30)
    new = make_text(tmpdir.join('new.pdf'), LEASE * 30, (400, 500))
    assert tools.compare_text(old, new) == []


def test_changes_near_each_other_are_one(tmpdir):
    old = make_text(tmpdir.join('old.pdf'), 'one two three four five')
    new = make_text(tmpdir.join('new.pdf'), 'one 2 three four 5')
    (change,) = tools.compare_text(old, new)
    assert change.parts == [
        ('same', 'one'),
        ('old', 'two'),
        ('new', '2'),
        ('same', 'three four'),
        ('old', 'five'),
        ('new', '5'),
    ]


def test_page_numbers(tmpdir):
    old = make_text(tmpdir.join('old.pdf'), LEASE * 30 + 'last word')
    new = make_text(tmpdir.join('new.pdf'), LEASE * 30 + 'last line', (400, 500))
    (change,) = tools.compare_text(old, new)
    assert change.old_page < change.new_page
    out = tmpdir.join('changes.txt')
    tools.write_changes([change], str(out))
    assert '[-word-] {+line+}' in out.read()


def test_only_added_or_removed(tmpdir):
    short = make_text(tmpdir.join('a.pdf'), 'one two')
    long = make_text(tmpdir.join('b.pdf'), 'zero one two three')
    assert [part for part in tools.compare_text(short, long)[0].parts] == [
        ('new', 'zero'),
        ('same', 'one two'),
        ('new', 'three'),
    ]
    assert [part for part in tools.compare_text(long, short)[0].parts] == [
        ('old', 'zero'),
        ('same', 'one two'),
        ('old', 'three'),
    ]


def test_scan(tmpdir):
    scan = make_scan(tmpdir.join('scan.pdf'), ['hello'])
    with pytest.raises(ValueError, match='no text in scan.pdf'):
        tools.compare_text(make_pdf(tmpdir.join('a.pdf'), [201]), scan)


def test_order_of_the_form_not_of_the_names(client, queue, tmpdir):
    old = make_text(tmpdir.join('old.pdf'), 'rent is 700')
    new = make_text(tmpdir.join('new.pdf'), 'rent is &lt;b&gt;')
    with open(old, 'rb') as a, open(new, 'rb') as b:
        files = [('files', ('z.pdf', BytesIO(a.read()))), ('files', ('a.pdf', BytesIO(b.read())))]
    url = client.post('/compare', files=files).url
    work()
    page = client.get(url).text
    assert '<del>700</del> <ins>&lt;b&gt;</ins>' in page
    assert '1 change<' in page
    assert b'[-700-] {+<b>+}' in client.get(f'{url}/file').content
    r = client.post('/compare', files=files + files[:1])
    assert (r.status_code, 'choose only 2 files' in r.text) == (400, True)


def test_pages_that_look_different(tmpdir):
    old = make_drawing(tmpdir.join('old.pdf'), [(100, 100)], [], [(50, 50)])
    new = make_drawing(tmpdir.join('new.pdf'), [(100, 100), (300, 500)], [])
    pairs, total = tools.compare_pages(old, new, str(tmpdir.join('pictures')))
    assert total == 3
    first, last = pairs
    assert (first.number, first.old, first.new) == (1, 'old-1.jpg', 'new-1.jpg')
    ((left, top, width, height),) = first.boxes
    # a square of 40 points at 300, 500 from the bottom of an a4 page
    assert left < 300 / A4[0] < left + width and top < 1 - 540 / A4[1] < top + height
    assert width < 0.12 and height < 0.1
    assert (last.number, last.old, last.new, last.boxes) == (3, 'old-3.jpg', '', [])
    out = str(tmpdir.join('changes.pdf'))
    tools.save_pairs(pairs, str(tmpdir.join('pictures')), out)
    assert 'page 3, new' in PdfReader(out).pages[1].extract_text()


def test_other_page_size_is_different(tmpdir):
    old = make_drawing(tmpdir.join('old.pdf'), [(100, 100)])
    new = make_drawing(tmpdir.join('new.pdf'), [(100, 100)], size=(400, 900))
    assert tools.compare_pages(old, new, str(tmpdir.join('pictures')))[0][0].boxes


def test_look_at_pages(client, queue, tmpdir):
    names = [make_drawing(tmpdir.join(f'{i}.pdf'), [(100 * i, 100)]) for i in (1, 2)]
    with open(names[0], 'rb') as a, open(names[1], 'rb') as b:
        url = client.post(
            '/compare',
            data={'look_at': 'pages'},
            files=[('files', ('a.pdf', a)), ('files', ('b.pdf', b))],
        ).url
    work()
    page = client.get(url).text
    assert '1 page changed' in page and page.count('<i style') == 4
    r = client.get(f'{url}/picture/old-1.jpg')
    assert (r.headers['Content-Type'], r.content[:2]) == ('image/jpeg', b'\xff\xd8')
    for name in ('old-2.jpg', '..%2Fview.json', 'view.json'):
        assert client.get(f'{url}/picture/{name}').status_code in (404, 422)


def test_same_text(client, queue, tmpdir):
    name = make_text(tmpdir.join('a.pdf'), LEASE)
    with open(name, 'rb') as a, open(name, 'rb') as b:
        url = client.post('/compare', files=[('files', ('a.pdf', a)), ('files', ('b.pdf', b))]).url
    work()
    assert 'Every word is the same' in client.get(url).text
