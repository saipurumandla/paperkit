from typing import List

from PyPDF2 import PdfFileMerger

from paperkit.tools.common import check_output, damaged, open_pdf, save


def merge(inputs: List[str], output: str) -> None:
    check_output(inputs, output)
    merger = PdfFileMerger()
    for name in inputs:
        reader = open_pdf(name)
        try:
            merger.append(reader)
        except Exception:
            raise damaged(name)
    save(merger, output)
    merger.close()
