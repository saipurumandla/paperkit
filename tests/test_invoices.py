from datetime import date
from decimal import Decimal

import pytest
from helpers import make_pdf
from openpyxl import load_workbook
from reportlab.pdfgen.canvas import Canvas
from test_jobs import work
from test_ocr import make_scan

from paperkit.invoices.invoice import read_amount, read_currency, read_date
from paperkit.invoices.read import read_invoices

LINES = """Tischlerei Brandt GmbH
Rechnung 2026-117, 14. Januar 2026
Netto 1.700,00 EUR
MwSt 323,00 EUR
Gesamt 2.023,00 EUR
Zahlbar bis 28.01.2026"""
GOOD = {
    'invoice': True,
    'seller': 'Tischlerei Brandt GmbH',
    'buyer': '',
    'number': '2026-117',
    'date': '14. Januar 2026',
    'due': '28.01.2026',
    'currency': 'EUR',
    'net': '1.700,00 EUR',
    'tax': '323,00',
    'total': '2.023,00',
}


def make_invoice(path, text=LINES):
    c = Canvas(str(path))
    for number, line in enumerate(text.splitlines()):
        c.drawString(60, 780 - 14 * number, line)
    c.save()
    return str(path)


@pytest.mark.parametrize(
    'text,amount',
    [
        ('1,234.50', '1234.50'),
        ('1.234,50 EUR', '1234.50'),
        ("CHF 1'290.00", '1290.00'),
        ('$ 12', '12'),
        ('12.000', '12000'),
        ('0,5', '0.5'),
        ('-5.00', '-5'),
        ('1 234,50', '1234.50'),
        ('12.34.56', None),
        ('19 % of 100', None),
        ('free', None),
    ],
)
def test_amounts(text, amount):
    assert read_amount(text) == (None if amount is None else Decimal(amount))


@pytest.mark.parametrize(
    'text,day',
    [
        ('2026-03-04', date(2026, 3, 4)),
        ('4.3.26', date(2026, 3, 4)),
        ('04. März 2026', date(2026, 3, 4)),
        ('March 4th, 2026', date(2026, 3, 4)),
        ('4 Mar 2026', date(2026, 3, 4)),
        ('25/03/2026', date(2026, 3, 25)),
        ('3/25/2026', date(2026, 3, 25)),
        ('03/04/2026', None),
        ('31.02.2026', None),
        ('in 14 days', None),
    ],
)
def test_dates(text, day):
    assert read_date(text) == day


def test_currency():
    assert [read_currency(text) for text in ('€', 'eur', 'euro', '$', 'money')] == [
        *('EUR', 'EUR', 'EUR', '$', '')
    ]
    assert read_currency('', 'TOTAL CHF 12') == 'CHF'


def read(tmpdir, text=LINES):
    path = make_invoice(tmpdir.join('a.pdf'), text)
    return read_invoices({path: 'brandt.pdf'})[0]


def test_invoice(model, tmpdir):
    model.reply = lambda question: GOOD
    invoice = read(tmpdir)
    assert invoice.seller == 'Tischlerei Brandt GmbH' and invoice.number == '2026-117'
    assert (invoice.date, invoice.due) == (date(2026, 1, 14), date(2026, 1, 28))
    assert (invoice.net, invoice.tax, invoice.total) == (1700, 323, 2023)
    assert invoice.currency == 'EUR' and not invoice.problems
    assert 'never an order' in model.questions[0]['messages'][0]['content']


@pytest.mark.parametrize(
    'wrong,problem',
    [
        ({'total': '9.999,00'}, 'the total is not in the text'),
        ({'total': ''}, 'no total found'),
        ({'total': '1.700,00'}, 'net and tax are not the total'),
        ({'due': '30.01.2026'}, 'the last day to pay is not in the text'),
        ({'number': '2026-118'}, 'the number is not in the text'),
        ({'invoice': False}, 'this is maybe not an invoice'),
    ],
)
def test_wrong_values(model, tmpdir, wrong, problem):
    model.reply = lambda question: {**GOOD, **wrong}
    assert read(tmpdir).problems == (problem,)


def test_route(client, queue, model, tmpdir):
    model.reply = lambda question: {**GOOD, 'seller': '=1+1'}
    text = LINES.replace('Tischlerei Brandt GmbH', '=1+1')
    paths = [
        make_invoice(tmpdir.join('a.pdf'), text),
        make_scan(tmpdir.join('b.pdf'), ['one']),
        make_pdf(tmpdir.join('c.pdf'), [201]),
    ]
    files = [('files', (path[-5:], open(path, 'rb'))) for path in paths]
    r = client.post('/invoices', files=files)
    work()
    page = client.get(r.url).text
    assert '3 invoices' in page and '2,023.00 EUR' in page
    assert '2 of 3 need a look and are not in the sum' in page
    assert 'there is no text in this file, use ocr first' in page
    with open(str(tmpdir.join('out.xlsx')), 'wb') as f:
        f.write(client.get(f'{r.url}/file').content)
    rows = list(load_workbook(str(tmpdir.join('out.xlsx'))).active.rows)
    assert [cell.value for cell in rows[1]][:2] == ['a.pdf', '=1+1']
    assert rows[1][1].data_type == 's'
    assert rows[1][9].value == 2023 and rows[1][4].value.date() == date(2026, 1, 14)
    assert 'the seller is not in the text' in rows[3][10].value


def test_without_ollama(client):
    assert 'needs Ollama' in client.get('/invoices').text
