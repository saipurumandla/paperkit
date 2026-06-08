import fitz
import pikepdf
import pytest
from helpers import widths
from reportlab.pdfgen.canvas import Canvas
from test_sign import key, letter  # noqa: F401

from paperkit import tools
from paperkit.checks.accessibility import check_accessibility


def make_rules(path, language='en'):
    texts = {
        'en': ['House rules', 'The door of the house is closed at ten and the garden is for all.'],
        'de': ['Hausordnung', 'Die Tür und das Tor sind ab zehn zu, der Garten ist für alle da.'],
    }
    title, text = texts[language]
    c = Canvas(str(path))
    c.setFont('Helvetica', 22)
    c.drawString(60, 760, title)
    c.setFont('Helvetica', 11)
    c.drawString(60, 700, text)
    c.save()
    return str(path)


@pytest.mark.parametrize('language,title', [('en', 'House rules'), ('de', 'Hausordnung')])
def test_guess(tmpdir, language, title):
    found = tools.look_at_names(make_rules(tmpdir.join('a.pdf'), language))
    assert found == {
        'now': {'title': '', 'language': ''},
        'guess': {'title': title, 'language': language},
    }


def test_no_guess(tmpdir):
    with fitz.open() as doc:
        doc.new_page()
        doc.save(str(tmpdir.join('a.pdf')))
    found = tools.look_at_names(str(tmpdir.join('a.pdf')))
    assert found['guess'] == {'title': '', 'language': ''}


def test_title_and_language(tmpdir):
    path, out = make_rules(tmpdir.join('a.pdf')), str(tmpdir.join('out.pdf'))
    tools.set_names(path, out, ' Rules  of the house ', 'en-GB')
    assert tools.look_at_names(out)['now'] == {'title': 'Rules of the house', 'language': 'en-GB'}
    good = {finding.title for finding in check_accessibility(out).findings if finding.good}
    assert {'Title', 'Language'} <= good
    with fitz.open(out) as doc:
        assert doc.metadata['title'] == 'Rules of the house'
    assert widths(out) == widths(path)


def test_empty_keeps_the_old(tmpdir):
    path = make_rules(tmpdir.join('a.pdf'))
    one, two = str(tmpdir.join('1.pdf')), str(tmpdir.join('2.pdf'))
    tools.set_names(path, one, 'Rules')
    tools.set_names(one, two, language='de')
    assert tools.look_at_names(two)['now'] == {'title': 'Rules', 'language': 'de'}
    with pytest.raises(ValueError, match='type a title'):
        tools.set_names(path, one, '  ')


def test_signed_file(tmpdir, letter, key):  # noqa: F811
    signed = str(tmpdir.join('signed.pdf'))
    tools.sign(letter, signed, key, 'blue7')
    with pytest.raises(ValueError, match='would break the signature'):
        tools.set_names(signed, str(tmpdir.join('out.pdf')), 'Rules')


def test_route(client, tmpdir):
    with open(make_rules(tmpdir.join('a.pdf')), 'rb') as f:
        data = f.read()
    r = client.post('/title/look', files={'files': ('a.pdf', data)})
    assert r.json()['guess']['title'] == 'House rules'
    assert client.post('/title/look', files={'files': ('a.pdf', b'x')}).status_code == 400
    r = client.post('/title', data={'title': 'Über uns'}, files={'files': ('a.pdf', data)})
    tmpdir.join('out.pdf').write_binary(r.content)
    with pikepdf.open(str(tmpdir.join('out.pdf'))) as pdf:
        assert str(pdf.docinfo.Title) == 'Über uns'
    r = client.post('/title', data={'language': 'x y'}, files={'files': ('a.pdf', data)})
    assert r.status_code == 400
