from io import BytesIO

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate

from helpers import make_pdf
from paperkit import tools
from test_jobs import work
from test_ocr import make_scan

LEASE = ('The rent is 700 euro per month. It is paid on the first day. Pets are allowed '
         'in the house when the other tenants agree. The landlord repairs the heating '
         'in one week. ')


def make_text(path, text, size=A4):
    SimpleDocTemplate(str(path), pagesize=size).build(
        [Paragraph(text, getSampleStyleSheet()['Normal'])])
    return str(path)


def test_changed_words(tmpdir):
    old = make_text(tmpdir.join('old.pdf'), LEASE)
    new = make_text(tmpdir.join('new.pdf'), LEASE.replace('700', '750').replace(
        'in one week', 'in one week or later'))
    first, second = tools.compare_text(old, new)
    assert first.parts == [('same', 'The rent is'), ('old', '700'), ('new', '750'),
                           ('same', 'euro per month. It is paid on the')]
    assert [part for part in second.parts if part[0] != 'same'] == [
        ('old', 'week.'), ('new', 'week or later.')]


def test_other_line_breaks_are_no_change(tmpdir):
    old = make_text(tmpdir.join('old.pdf'), LEASE * 30)
    new = make_text(tmpdir.join('new.pdf'), LEASE * 30, (400, 500))
    assert tools.compare_text(old, new) == []


def test_changes_near_each_other_are_one(tmpdir):
    old = make_text(tmpdir.join('old.pdf'), 'one two three four five')
    new = make_text(tmpdir.join('new.pdf'), 'one 2 three four 5')
    (change,) = tools.compare_text(old, new)
    assert change.parts == [('same', 'one'), ('old', 'two'), ('new', '2'),
                            ('same', 'three four'), ('old', 'five'), ('new', '5')]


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
        ('new', 'zero'), ('same', 'one two'), ('new', 'three')]
    assert [part for part in tools.compare_text(long, short)[0].parts] == [
        ('old', 'zero'), ('same', 'one two'), ('old', 'three')]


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


def test_same_text(client, queue, tmpdir):
    name = make_text(tmpdir.join('a.pdf'), LEASE)
    with open(name, 'rb') as a, open(name, 'rb') as b:
        url = client.post('/compare', files=[('files', ('a.pdf', a)), ('files', ('b.pdf', b))]).url
    work()
    assert 'Every word is the same' in client.get(url).text
