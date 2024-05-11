import pikepdf
import pytest
from helpers import make_pdf, widths

from paperkit import tools


@pytest.mark.parametrize(
    'tool',
    [
        lambda name, output: tools.watermark(name, output, 'Draft'),
        lambda name, output: tools.add_page_numbers(name, output),
        tools.repair,
        tools.remove_hidden_data,
    ],
)
def test_broken_metadata(tmpdir, tool):
    pdf = pikepdf.open(make_pdf(tmpdir.join('a.pdf'), [101]))
    pdf.Root.Metadata = pikepdf.Stream(pdf, b'<x>not xmp</x>')
    name, out = str(tmpdir.join('b.pdf')), str(tmpdir.join('out.pdf'))
    pdf.save(name, fix_metadata_version=False)
    tool(name, out)
    assert widths(out) == [101]
