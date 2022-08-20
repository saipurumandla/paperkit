import json
from typing import Dict, List, Tuple, Union

import fitz
import pikepdf

from paperkit.tools.common import check_output, damaged, open_pdf
from paperkit.tools.hidden import remove_keys
from paperkit.tools.stamp import inherited

READ_ONLY = 1
PUSH_BUTTON = 1 << 16
Values = Dict[str, Union[str, bool]]


def parse_values(text: str) -> Values:
    try:
        values = json.loads(text or '{}')
    except ValueError:
        raise ValueError('the values must be json, like {"name": "Anna"}')
    if not isinstance(values, dict) or not values:
        raise ValueError('fill at least one field')
    for name, value in values.items():
        if not isinstance(value, (str, bool)):
            raise ValueError(f'the value of "{name}" must be a text, true or false')
        if isinstance(value, str) and len(value) > 20000:
            raise ValueError(f'the text in "{name}" is too long')
    return values


def full_name(field: pikepdf.Object) -> str:
    names: List[str] = []
    while True:
        if '/T' in field:
            names.insert(0, str(field.T))
        if '/Parent' not in field or len(names) > 50:
            return '.'.join(names)
        field = field.Parent


def widgets(pdf: pikepdf.Pdf) -> List[pikepdf.Object]:
    return [note for page in pdf.pages if '/Annots' in page for note in page.Annots
            if '/Subtype' in note and note.Subtype == '/Widget']


def read_kind(widget: pikepdf.Object) -> Tuple[str, int]:
    kind, flags = inherited(widget, '/FT'), inherited(widget, '/Ff')
    return '' if kind is None else str(kind), 0 if flags is None else int(flags)


def check_form(pdf: pikepdf.Pdf, values: Values) -> None:
    fields = {}
    for widget in widgets(pdf):
        kind, flags = read_kind(widget)
        if kind == '/Sig' and inherited(widget, '/V') is not None:
            raise ValueError('this file is signed, a change would break the signature')
        if kind in ('/Tx', '/Ch') or kind == '/Btn' and not flags & PUSH_BUTTON:
            fields[full_name(widget)] = kind, flags, widget
    if not fields:
        form = pdf.Root.AcroForm if '/AcroForm' in pdf.Root else {}
        raise ValueError('this form only works in adobe reader' if '/XFA' in form
                         else 'there is no form in this file')
    for name, value in values.items():
        if name not in fields:
            raise ValueError(f'there is no field with the name "{name}"')
        kind, flags, widget = fields[name]
        if flags & READ_ONLY:
            raise ValueError(f'the field "{name}" can not be changed')
        if kind != '/Btn':
            check_text(name, value, inherited(widget, '/MaxLen'))


def check_text(name: str, value: Union[str, bool], most: int) -> None:
    if not isinstance(value, str):
        raise ValueError(f'the field "{name}" needs a text')
    if most is not None and len(value) > int(most):
        raise ValueError(f'"{name}" can have {int(most)} letters')
    try:
        value.encode('cp1252')
    except UnicodeEncodeError:
        raise ValueError(f'only latin letters work in "{name}"')


def write_texts(doc: fitz.Document, values: Values) -> None:
    texts = (fitz.PDF_WIDGET_TYPE_TEXT, fitz.PDF_WIDGET_TYPE_COMBOBOX, fitz.PDF_WIDGET_TYPE_LISTBOX)
    for page in doc:
        for widget in page.widgets(types=texts):
            if widget.field_name in values:
                widget.field_value = values[widget.field_name]
                widget.update()


def set_buttons(pdf: pikepdf.Pdf, values: Values) -> None:
    """A check box is true or false, for radio buttons it is the name of the choice."""
    for widget in widgets(pdf):
        name = full_name(widget)
        if read_kind(widget)[0] != '/Btn' or name not in values:
            continue
        states = [key for key in widget.AP.N.keys() if key != '/Off']
        value = values[name]
        if isinstance(value, bool):
            state = states[0] if value and states else '/Off'
        else:
            state = '/' + value if '/' + value in states else '/Off'
        widget.AS = pikepdf.Name(state)
        field = widget
        while '/T' not in field and '/Parent' in field:
            field = field.Parent
        if state != '/Off' or isinstance(value, bool) or not value:
            field.V = pikepdf.Name(state)


def fill_form(name: str, output: str, values: str) -> None:
    check_output([name], output)
    open_pdf(name)
    wanted = parse_values(values)
    try:
        with pikepdf.open(name) as pdf:
            check_form(pdf, wanted)
        texts = output + '-texts'
        with fitz.open(name) as doc:
            write_texts(doc, wanted)
            doc.save(texts)
        with pikepdf.open(texts) as pdf:
            set_buttons(pdf, wanted)
            # adobe reader would show the empty xfa form
            remove_keys(pdf.Root.AcroForm, ['/XFA'])
            pdf.save(output, fix_metadata_version=False)
    except (pikepdf.PdfError, TypeError, AttributeError, KeyError, IndexError,
            RuntimeError):
        raise damaged(name)
