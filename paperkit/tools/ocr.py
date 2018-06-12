import glob
import os
import sys

from paperkit.tools.common import check_output, open_pdf, run_program

ERRORS = {
    3: 'ocr is not installed correctly on this server',
    6: 'this file has text already, you can search it as it is',
}


def ocr(name, output, progress=None):
    """Put invisible text behind the scanned pages."""
    check_output([name], output)
    pages = open_pdf(name).getNumPages()
    folder = os.path.dirname(os.path.abspath(name))

    def watch(text):
        # ocrmypdf prints nothing useful, but every page leaves a file with its text
        ready = glob.glob(os.path.join(glob.escape(folder), '*', '0*.hocr'))
        if progress:
            progress(min(len(ready), pages), pages)
    run_program([sys.executable, '-m', 'ocrmypdf', '--output-type', 'pdf', '--quiet',
                 '--skip-big', '100', name, output], name, watch, errors=ERRORS)
