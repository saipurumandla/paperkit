import pytest
from helpers import make_pdf
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import ListFlowable, Paragraph, Preformatted, SimpleDocTemplate
from test_jobs import work
from test_ocr import make_scan

from paperkit import tools

NORMAL = getSampleStyleSheet()['Normal']


def convert(tmpdir, *parts):
    path, out = str(tmpdir.join('a.pdf')), str(tmpdir.join('out.md'))
    parts = [Paragraph(part, NORMAL) if isinstance(part, str) else part for part in parts]
    SimpleDocTemplate(path).build(parts)
    tools.pdf_to_markdown(path, out)
    with open(out, encoding='utf-8') as f:
        return f.read()


def test_paragraphs(tmpdir):
    long = 'This sentence goes over more than one line of the page. ' * 4
    loose = ParagraphStyle('loose', NORMAL, spaceAfter=12)
    text = convert(tmpdir, Paragraph(long, loose), Paragraph('The next one.', loose))
    assert text == f'{long.strip()}\n\nThe next one.\n'


def test_bold_and_italic(tmpdir):
    text = convert(tmpdir, 'Pay <b>until 1 May</b>, <i>not later</i>. <b><i>Really</i></b>.')
    assert text == 'Pay **until 1 May**, *not later*. ***Really***.\n'


def test_code(tmpdir):
    code = Preformatted('if a < b:\n    run()', getSampleStyleSheet()['Code'])
    assert '```\nif a < b:\n    run()\n```' in convert(tmpdir, code)
    assert 'use `pip_x` here' in convert(tmpdir, 'use <font face="Courier">pip_x</font> here')


@pytest.mark.parametrize(
    'text,expected',
    [
        ('1 * 2 * 3', r'1 \* 2 \* 3'),
        ('&lt;script&gt; [a](b)', r'\<script\> \[a\](b)'),
        ('# not a title', r'\# not a title'),
        ('snake_case_name', r'snake\_case\_name'),
    ],
)
def test_signs_of_markdown(tmpdir, text, expected):
    assert convert(tmpdir, text) == expected + '\n'


def test_lists(tmpdir):
    long = 'Bread ' + 'and butter ' * 20
    text = convert(
        tmpdir,
        ListFlowable([Paragraph(long, NORMAL), Paragraph('Milk', NORMAL)], bulletType='bullet'),
        ListFlowable([Paragraph('Wash', NORMAL), Paragraph('Cut', NORMAL)]),
    )
    assert f'- {long.strip()}\n- Milk' in text


def test_word_cut_at_the_end_of_a_line(tmpdir):
    assert convert(tmpdir, 'The agree-<br/>ment of Baden-<br/>Baden') == (
        'The agreement of Baden-Baden\n'
    )


def test_only_some_pages(tmpdir):
    out, seen = str(tmpdir.join('out.md')), []
    path = make_pdf(tmpdir.join('a.pdf'), [201, 202, 203])
    texts = tools.pdf_to_markdown(path, out, '1,3', lambda *done: seen.append(done))
    assert texts == {1: 'width 201', 3: 'width 203'}
    assert seen == [(1, 2), (2, 2)]


def test_scan(tmpdir):
    with pytest.raises(ValueError, match='use ocr first'):
        tools.pdf_to_markdown(make_scan(tmpdir.join('a.pdf'), ['one']), str(tmpdir.join('o.md')))


def test_result_page(client, queue, tmpdir):
    with open(make_pdf(tmpdir.join('a.pdf'), [201, 202]), 'rb') as f:
        r = client.post('/markdown', data={'pages': '2'}, files={'files': ('a.pdf', f)})
    work()
    page = client.get(r.url).text
    assert '<pre>width 202</pre>' in page and 'width 201' not in page
    assert client.get(f'{r.url}/picture/page-2.jpg').status_code == 200
    assert client.get(f'{r.url}/file').text == 'width 202\n'
