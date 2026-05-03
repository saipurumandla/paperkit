from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from paperkit.invoices.invoice import Invoice

COLUMNS = {
    'file': 'File',
    'seller': 'From',
    'buyer': 'To',
    'number': 'Number',
    'date': 'Date',
    'due': 'Pay until',
    'currency': 'Currency',
    'net': 'Without tax',
    'tax': 'Tax',
    'total': 'Total',
    'source': 'Read from',
    'problems': 'Look at',
}


def save_invoices(invoices: list[Invoice], output: str) -> None:
    book = Workbook()
    sheet = book.active
    sheet.title = 'Invoices'
    sheet.append(list(COLUMNS.values()))
    for row, invoice in enumerate(invoices, 2):
        for column, key in enumerate(COLUMNS, 1):
            value = getattr(invoice, key)
            if key == 'problems':
                value = ', '.join(value)
            if isinstance(value, str):
                value = ILLEGAL_CHARACTERS_RE.sub('', value)
            cell = sheet.cell(row, column, value or None)
            if cell.data_type == 'f':
                # text from a stranger must not become a formula
                cell.data_type = 's'
            if key in ('net', 'tax', 'total'):
                cell.value = value
                cell.number_format = '#,##0.00'
            if key in ('date', 'due'):
                cell.number_format = 'yyyy-mm-dd'
    for column in range(1, len(COLUMNS) + 1):
        width = max(len(str(cell.value or '')) for cell in sheet[get_column_letter(column)])
        sheet.column_dimensions[get_column_letter(column)].width = min(width + 3, 50)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    sheet.freeze_panes = 'A2'
    book.save(output)
