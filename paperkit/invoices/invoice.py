import re
from datetime import date, datetime
from decimal import Decimal
from typing import NamedTuple

MONTHS = {
    **{
        name: number
        for number, name in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split(), 1)
    },
    'mär': 3,
    'mai': 5,
    'okt': 10,
    'dez': 12,
}
DAY_FIRST = re.compile(r'\b(\d{1,2})(?:st|nd|rd|th|\.)? ([a-zä]{3})[a-zä]*\.?,? (\d{4})\b')
MONTH_FIRST = re.compile(r'\b([a-zä]{3})[a-zä]*\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})\b')
CURRENCIES = {'€': 'EUR', 'EURO': 'EUR', '£': 'GBP'}
# the prices are rounded in every line of an invoice
ROUNDING = Decimal('0.05')


class Invoice(NamedTuple):
    file: str
    seller: str = ''
    buyer: str = ''
    number: str = ''
    date: date | None = None
    due: date | None = None
    currency: str = ''
    net: Decimal | None = None
    tax: Decimal | None = None
    total: Decimal | None = None
    source: str = ''
    problems: tuple[str, ...] = ()


def read_amount(text: str) -> Decimal | None:
    """Reads 1,234.50 and 1.234,50 EUR. The last sign with one or two digits is for cents."""
    numbers = re.findall(r'-?\d[\d.,\' \xa0]*', text)
    if len(numbers) != 1:
        return None
    number = re.sub(r"[' \xa0]", '', numbers[0]).rstrip('.,')
    cents = re.fullmatch(r'(-?[\d.,]*?)[.,](\d{1,2})', number)
    whole, rest = cents.groups() if cents else (number, '0')
    if not re.fullmatch(r'-?\d{1,3}([.,]\d{3})*|-?\d+', whole):
        return None
    return Decimal(re.sub(r'[.,]', '', whole) + '.' + rest)


def read_date(text: str) -> date | None:
    """None when it can be two days, like 03/04/2026."""
    text = text.strip().lower()
    try:
        if found := re.search(r'\b(\d{4})-(\d\d)-(\d\d)\b', text):
            year, month, day = found.groups()
        elif found := re.search(r'\b(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4}|\d\d)\b', text):
            day, month, year = found.groups()
        elif found := re.search(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b', text):
            day, month, year = found.groups()
            if int(month) > 12:
                day, month = month, day
            elif int(day) <= 12 and day != month:
                return None
        elif found := DAY_FIRST.search(text):
            day, name, year = found.groups()
            month = MONTHS[name]
        elif found := MONTH_FIRST.search(text):
            name, day, year = found.groups()
            month = MONTHS[name]
        else:
            return None
        return datetime(int(year) + (2000 if len(year) == 2 else 0), int(month), int(day)).date()
    except (KeyError, ValueError):
        return None


def read_currency(text: str, document: str = '') -> str:
    text = text.strip().upper()
    if text not in CURRENCIES and not re.fullmatch(r'[A-Z]{3}|\$', text):
        # a dollar can be from many countries, so it stays a sign
        found = re.search(r'[€£$]|\b(EURO?|USD|GBP|CHF)\b', document)
        text = found.group() if found else ''
    return CURRENCIES.get(text, text)


def check_sum(invoice: Invoice) -> Invoice:
    net, tax, total = invoice.net, invoice.tax, invoice.total
    if net is None or tax is None or total is None or abs(net + tax - total) <= ROUNDING:
        return invoice
    return invoice._replace(problems=(*invoice.problems, 'net and tax are not the total'))
