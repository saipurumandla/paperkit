import fitz

from paperkit.tools.common import NothingToDo, check_output, damaged, open_pdf

LINKS = (fitz.PDF_ANNOT_LINK, fitz.PDF_ANNOT_POPUP)


def count_parts(doc: fitz.Document) -> tuple[int, int]:
    """How many form fields and how many notes."""
    fields = notes = 0
    for page in doc:
        for _, kind, _ in page.annot_xrefs():
            fields += kind == fitz.PDF_ANNOT_WIDGET
            notes += kind != fitz.PDF_ANNOT_WIDGET and kind not in LINKS
    return fields, notes


def flatten(name: str, output: str, what: str = 'all') -> None:
    """Fields and notes become part of the page, so nobody can change or move them."""
    check_output([name], output)
    open_pdf(name)
    try:
        with fitz.open(name) as doc:
            fields, notes = count_parts(doc)
            forms, others = bool(fields) and what != 'notes', bool(notes) and what != 'form'
            if not forms and not others:
                missing = {'form': 'form fields', 'notes': 'notes'}
                raise NothingToDo(f'there are no {missing.get(what, "form fields or notes")} here')
            doc.bake(annots=others, widgets=forms)
            if forms:
                doc.xref_set_key(doc.pdf_catalog(), 'AcroForm', 'null')
            doc.save(output, garbage=3, deflate=True)
    except ValueError:
        raise
    except Exception:
        raise damaged(name)
