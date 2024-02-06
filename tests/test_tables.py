import pytest
from openpyxl import load_workbook
from reportlab.lib import colors
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table
from reportlab.lib.styles import getSampleStyleSheet

from helpers import make_pdf
from paperkit import tools
from paperkit.tools.tables import to_number
from test_ocr import make_scan

GRID = [('GRID', (0, 0), (-1, -1), 1, colors.black)]
BILL = [['Item', 'Count', 'Price'], ['Chair', '2', '1,049.90'], ['Table, big', '1', '120.00']]


def make_tables(path, *tables, style=GRID):
    parts = [Paragraph('Bill for Anna', getSampleStyleSheet()['Normal'])]
    for rows in tables:
        parts += [Table(rows, style=style), PageBreak()]
    SimpleDocTemplate(str(path)).build(parts)
    return str(path)


def read(path):
    return {sheet.title: [list(row) for row in sheet.values] for sheet in load_workbook(path)}


def test_every_table_has_a_sheet(tmpdir):
    name = make_tables(tmpdir.join('a.pdf'), BILL, [['A', 'B'], ['x', '-3']])
    out, seen = str(tmpdir.join('out.xlsx')), []
    tools.extract_tables(name, out, progress=lambda *done: seen.append(done))
    assert read(out) == {
        '1, page 1': [['Item', 'Count', 'Price'], ['Chair', 2, 1049.9], ['Table, big', 1, 120]],
        '2, page 2': [['A', 'B'], ['x', -3]]}
    assert seen[0][0] == 1 and len(seen) == seen[0][1]


def test_table_without_lines(tmpdir):
    name = make_tables(tmpdir.join('a.pdf'), BILL, style=[])
    out = str(tmpdir.join('out.xlsx'))
    with pytest.raises(ValueError, match='try it without lines'):
        tools.extract_tables(name, out)
    tools.extract_tables(name, out, 'gaps')
    assert read(out) == {
        '1, page 1': [['Item', 'Count', 'Price'], ['Chair', 2, 1049.9], ['Table, big', 1, 120]]}


def test_empty_cell_stays_in_its_column(tmpdir):
    rows = [['Day', 'In', 'Out'], ['1 May', '20', '30'], ['2 May', '', '45'], ['3 May', '15', '']]
    name = make_tables(tmpdir.join('a.pdf'), rows, style=[])
    assert tools.find_tables(name, 'gaps')[0].rows == rows


def test_only_one_page(tmpdir):
    name = make_tables(tmpdir.join('a.pdf'), BILL, [['A', 'B'], ['x', 'y']])
    out = str(tmpdir.join('out.xlsx'))
    tools.extract_tables(name, out, pages='2')
    assert list(read(out)) == ['1, page 2']


def test_text_is_never_a_formula(tmpdir):
    evil = '=HYPERLINK("http://example.com","open")'
    name = make_tables(tmpdir.join('a.pdf'), [['A', 'B'], [evil, '+1']])
    out = str(tmpdir.join('out.xlsx'))
    tools.extract_tables(name, out)
    cells = load_workbook(out).active[2]
    assert [(cell.value, cell.data_type) for cell in cells] == [(evil, 's'), ('+1', 's')]


@pytest.mark.parametrize('text,number', [
    ('12', 12), ('0', 0), ('-5', -5), ('1,234,567', 1234567), ('1,234.50', 1234.5), ('0.5', 0.5),
    ('1.234,50', 1234.5), ('12,5', 12.5),
    ('1.234', '1.234'), ('1,234', '1,234'), ('007', '007'), ('1,23,456', '1,23,456'), ('12.05.2023', '12.05.2023'),
    ('', ''), ('5 €', '5 €'), ('1.2.3', '1.2.3'), ('4111111111111111', '4111111111111111'),
])
def test_numbers(text, number):
    assert to_number(text) == number


def test_no_table_and_no_text(tmpdir):
    out = str(tmpdir.join('out.xlsx'))
    with pytest.raises(ValueError, match='found no table'):
        tools.extract_tables(make_pdf(tmpdir.join('a.pdf'), [201]), out)
    with pytest.raises(ValueError, match='use ocr first'):
        tools.extract_tables(make_scan(tmpdir.join('b.pdf'), ['hello']), out)
