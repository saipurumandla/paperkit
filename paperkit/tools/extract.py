import os
from typing import List

from paperkit.tools.common import run_program


def extract_images(name: str, outdir: str) -> List[str]:
    os.makedirs(outdir, exist_ok=True)
    run_program(['pdfimages', '-j', '-png', name, os.path.join(outdir, 'image')], name)
    files = [os.path.join(outdir, f) for f in sorted(os.listdir(outdir))]
    if not files:
        raise ValueError(f'no images in {os.path.basename(name)}')
    return files
