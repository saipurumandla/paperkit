import fitz
import pytest
from helpers import make_pdf
from reportlab.pdfgen.canvas import Canvas

from paperkit import tools


@pytest.fixture
def form(tmpdir):
    plain, path = str(tmpdir.join('plain.pdf')), str(tmpdir.join('a.pdf'))
    c = Canvas(plain)
    c.drawString(60, 740, 'Name')
    c.acroForm.textfield(name='name', value='Anna', x=60, y=700, width=200, height=20)
    c.acroForm.checkbox(name='agree', checked=True, x=60, y=650)
    c.linkURL('https://example.org/', (60, 600, 200, 620))
    c.save()
    with fitz.open(plain) as doc:
        doc[0].add_highlight_annot(doc[0].search_for('Name')[0])
        doc.save(path)
    return path


def look(path):
    with fitz.open(path) as doc:
        page = doc[0]
        return len(list(page.widgets())), len(list(page.annots())), page.get_pixmap().samples


def test_all(tmpdir, form):
    out = str(tmpdir.join('out.pdf'))
    tools.flatten(form, out)
    assert look(out)[:2] == (0, 0)
    # the color of a mark can be rounded in another way
    assert max(abs(x - y) for x, y in zip(look(out)[2], look(form)[2], strict=True)) < 10
    with fitz.open(out) as doc:
        assert 'Anna' in doc[0].get_text()
        assert doc[0].get_links()[0]['uri'] == 'https://example.org/'


@pytest.mark.parametrize('what,left', [('form', (0, 1)), ('notes', (2, 0))])
def test_only_one_kind(tmpdir, form, what, left):
    out = str(tmpdir.join('out.pdf'))
    tools.flatten(form, out, what)
    assert look(out)[:2] == left


@pytest.mark.parametrize(
    'what,error',
    [
        ('all', 'no form fields or notes here'),
        ('form', 'no form fields here'),
        ('notes', 'no notes here'),
    ],
)
def test_nothing_to_do(tmpdir, what, error):
    path = make_pdf(tmpdir.join('a.pdf'), [201])
    with pytest.raises(ValueError, match=error):
        tools.flatten(path, str(tmpdir.join('out.pdf')), what)


def test_route(client, form):
    with open(form, 'rb') as f:
        r = client.post('/flatten', data={'what': 'form'}, files={'files': ('a.pdf', f)})
    assert r.headers['content-disposition'] == 'attachment; filename="flat.pdf"'
    assert client.post('/flatten', data={'what': 'x'}, files={'files': b'x'}).status_code == 400
