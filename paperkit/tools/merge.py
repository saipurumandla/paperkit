from typing import List

from pypdf import PdfWriter

from paperkit.tools.common import check_output, damaged, open_pdf, save


def merge(inputs: List[str], output: str) -> None:
    check_output(inputs, output)
    writer = PdfWriter()
    for name in inputs:
        reader = open_pdf(name)
        try:
            writer.append(reader)
        except Exception:
            raise damaged(name)
    save(writer, output)
    writer.close()
