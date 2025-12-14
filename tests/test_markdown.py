import pytest
from helpers import make_pdf
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    ListFlowable,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
)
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


def test_titles(tmpdir):
    styles = getSampleStyleSheet()
    body = 'This is the normal text of the letter. ' * 5
    text = convert(
        tmpdir,
        Paragraph('Offer for the new <i>roof</i>', styles['Title']),
        body,
        Paragraph('1. What we do', styles['Heading2']),
        body,
        Paragraph('<b>Material</b>', NORMAL),
        Spacer(1, 12),
        '<b>Price:</b> 900 euro',
        Paragraph('2. When we come', styles['Heading2']),
        '<b>Really.</b>',
    )
    titles = [line for line in text.splitlines() if line.startswith('#')]
    assert titles == [
        '# Offer for the new *roof*',
        '## 1. What we do',
        '### Material',
        '## 2. When we come',
    ]
    assert '**Price:** 900 euro' in text and '**Really.**' in text


def test_table(tmpdir):
    rows = [['Item', 'Price'], ['Chair | blue', '49.90'], ['Table', '']]
    table = Table(rows, style=[('GRID', (0, 0), (-1, -1), 1, colors.black)])
    text = convert(tmpdir, 'This is before the table.', table, 'This is after the table.')
    assert text == (
        'This is before the table.\n\n'
        '| Item | Price |\n| --- | --- |\n| Chair \\| blue | 49.90 |\n| Table |  |\n\n'
        'This is after the table.\n'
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
