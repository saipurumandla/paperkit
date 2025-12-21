import os

import pikepdf
from PIL import ImageCms

from paperkit.tools.common import (
    Progress,
    check_output,
    damaged,
    open_pdf,
    run_program,
)

# tells the reader what the colors mean, every pdf/a file needs it
DEFINITION = """%!
[ /_objdef {{icc}} /type /stream /OBJ pdfmark
[ {{icc}} << /N 3 >> /PUT pdfmark
[ {{icc}} ({icc}) (r) file /PUT pdfmark
[ /_objdef {{intent}} /type /dict /OBJ pdfmark
[ {{intent}} << /Type /OutputIntent /S /GTS_PDFA1 /DestOutputProfile {{icc}}
  /OutputConditionIdentifier (sRGB) >> /PUT pdfmark
[ {{Catalog}} << /OutputIntents [ {{intent}} ] >> /PUT pdfmark
"""


def finish(pdf: pikepdf.Pdf) -> None:
    """What ghostscript leaves in the file, but pdf/a does not allow."""
    if '/Names' in pdf.Root and '/EmbeddedFiles' in pdf.Root.Names:
        del pdf.Root.Names['/EmbeddedFiles']
    for page in pdf.pages:
        for note in page.get('/Annots', []):
            if '/FS' in note:
                del note['/FS']
    if '/AF' in pdf.Root:
        del pdf.Root['/AF']
    layers = pdf.Root.get('/OCProperties')
    if layers is not None:
        if '/Configs' in layers:
            del layers['/Configs']
        if '/AS' in layers.D:
            del layers.D['/AS']
        layers.D.Name = pikepdf.String('Layers')
        layers.D.Order = layers.OCGs


def convert_to_pdfa(name: str, output: str, progress: Progress | None = None) -> None:
    """PDF/A-2b: the file has its own fonts and colors, so it looks the same in many years."""
    check_output([name], output)
    pages = len(open_pdf(name).pages)
    with open(name, 'rb') as f:
        # ghostscript runs anything else as a postscript program
        if f.read(5) != b'%PDF-':
            raise damaged(name)
    icc, definition = output + '.icc', output + '.ps'
    with open(icc, 'wb') as f:
        f.write(ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
    with open(definition, 'w') as f:
        f.write(DEFINITION.format(icc=icc))

    def watch(text: str) -> None:
        if progress:
            progress(text.count('\nPage '), pages)

    try:
        run_program(
            [
                'gs',
                '-dSAFER',
                '--permit-file-read=' + icc,
                '-dBATCH',
                '-dNOPAUSE',
                '-sDEVICE=pdfwrite',
                '-dPDFA=2',
                # leaves out what an archive can not have, like scripts and sound
                '-dPDFACompatibilityPolicy=1',
                '-sColorConversionStrategy=RGB',
                '-dAutoRotatePages=/None',
                '-sOutputFile=' + output,
                definition,
                name,
            ],
            name,
            watch,
        )
    finally:
        os.remove(icc)
        os.remove(definition)
    if len(open_pdf(output).pages) != pages:
        raise damaged(name)
    plain = output + '.plain'
    os.rename(output, plain)
    try:
        with pikepdf.open(plain) as pdf:
            if pdf.open_metadata().pdfa_status != '2B':
                raise ValueError('this file can not become a pdf/a, maybe a font is missing in it')
            finish(pdf)
            # also corrects the lengths that ghostscript writes wrong
            pdf.save(output)
    finally:
        os.remove(plain)
