import re
import zlib
from datetime import date, datetime
from decimal import Decimal
from xml.etree.ElementTree import Element, ParseError

import pikepdf
from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

from paperkit.invoices.invoice import Invoice, check_sum
from paperkit.tools.common import damaged, open_pdf

# the names from the rules of Factur-X, ZUGFeRD and XRechnung
NAMES = ('factur-x.xml', 'zugferd-invoice.xml', 'xrechnung.xml')
MOST_BYTES = 5 * 1000 * 1000
CREDIT_NOTES = ('261', '381', '396')


def unpack(stream: pikepdf.Object) -> bytes:
    """A small file can unpack to many gigabytes, so it stops at a size."""
    data = stream.read_raw_bytes()
    filters = stream.get('/Filter')
    if filters in ('/FlateDecode', ['/FlateDecode']) and '/DecodeParms' not in stream:
        data = zlib.decompressobj().decompress(data, MOST_BYTES + 1)
    elif filters is not None:
        raise ValueError('the invoice data is packed in a way paperkit does not know')
    if len(data) > MOST_BYTES:
        raise ValueError('the invoice data in this file is too big')
    return data


def find_xml(path: str) -> bytes | None:
    open_pdf(path)
    try:
        with pikepdf.open(path) as pdf:
            for name in pdf.attachments:
                if name.lower() in NAMES:
                    files = pdf.attachments[name].obj.EF
                    return unpack(files.F if '/F' in files else files.UF)
    except (pikepdf.PdfError, zlib.error, AttributeError, KeyError, TypeError):
        raise damaged(path)
    return None


def first(root: Element, *names: str) -> Element:
    """The names are a bit different in every version."""
    for name in names:
        found = root.find('.//{*}' + name)
        if found is not None:
            return found
    return Element(names[0])


def text_at(element: Element, name: str) -> str:
    return ' '.join((element.findtext('{*}' + name) or '').split())[:200]


def read_day(element: Element) -> date | None:
    """Days are written like 20260502."""
    text = ' '.join(''.join(element.itertext()).split())
    try:
        return datetime.strptime(text[:8], '%Y%m%d').date()
    except ValueError:
        return None


def read_sum(sums: Element, name: str, currency: str) -> Decimal | None:
    """The tax can be there two times, the second one is in another currency."""
    found = sums.findall('{*}' + name)
    same = [one for one in found if one.get('currencyID', currency) == currency]
    for one in same or found[:1]:
        if re.fullmatch(r'-?\d{1,15}(\.\d{1,4})?', (one.text or '').strip()):
            return Decimal(one.text.strip())
    return None


def read_xml(data: bytes, name: str) -> Invoice:
    try:
        root = fromstring(data, forbid_dtd=True)
    except (ParseError, DefusedXmlException, ValueError, LookupError):
        raise ValueError('the invoice data in this file is broken')
    head = first(root, 'ExchangedDocument', 'HeaderExchangedDocument')
    sums = first(
        root,
        'SpecifiedTradeSettlementHeaderMonetarySummation',
        'SpecifiedTradeSettlementMonetarySummation',
    )
    currency = ''.join(first(root, 'InvoiceCurrencyCode').itertext()).strip()[:3]
    problems = []
    if text_at(head, 'TypeCode') in CREDIT_NOTES:
        problems.append('this is a credit note, the money comes back')
    total = read_sum(sums, 'GrandTotalAmount', currency)
    if total is None:
        problems.append('no total found')
    return check_sum(
        Invoice(
            name,
            text_at(first(root, 'SellerTradeParty'), 'Name'),
            text_at(first(root, 'BuyerTradeParty'), 'Name'),
            text_at(head, 'ID'),
            read_day(first(head, 'IssueDateTime')),
            read_day(first(root, 'DueDateDateTime')),
            currency,
            read_sum(sums, 'TaxBasisTotalAmount', currency),
            read_sum(sums, 'TaxTotalAmount', currency),
            total,
            'xml in the pdf',
            tuple(problems),
        )
    )
