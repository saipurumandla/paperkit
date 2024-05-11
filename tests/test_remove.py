import pikepdf
import pytest
from helpers import make_pdf, secret_pages, widths

from paperkit import tools


@pytest.fixture
def five(tmpdir):
    return make_pdf(tmpdir.join('five.pdf'), [301, 302, 303, 304, 305])


def test_remove_pages(tmpdir, five):
    out = str(tmpdir.join('out.pdf'))
    tools.remove(five, out, '1,3-4')
    assert widths(out) == [302, 305]


def test_remove_every_page(tmpdir, five):
    out = tmpdir.join('out.pdf')
    with pytest.raises(ValueError):
        tools.remove(five, str(out), '1-5')
    assert not out.check()


def linked_pages(path):
    """Four pages, page 1 has a link to page 3 and page 4 to page 2."""
    pdf = pikepdf.open(make_pdf(path, [300] * 4))
    for number, page in enumerate(pdf.pages, 1):
        page.Contents = pikepdf.Stream(pdf, f'% secret {number}'.encode())
    for start, target in ((0, 2), (3, 1)):
        pdf.pages[start].Annots = pikepdf.Array(
            [
                pdf.make_indirect(
                    pikepdf.Dictionary(
                        Type=pikepdf.Name.Annot,
                        Subtype=pikepdf.Name.Link,
                        Rect=[0, 0, 9, 9],
                        Dest=[pdf.pages[target].obj, pikepdf.Name.Fit],
                    )
                )
            ]
        )
    pdf.save(str(path) + '-linked')
    return str(path) + '-linked'


def test_removed_page_is_gone(tmpdir):
    out = str(tmpdir.join('out.pdf'))
    tools.remove(linked_pages(tmpdir.join('a.pdf')), out, '3')
    assert secret_pages(out) == {1, 2, 4}


def test_split_files_have_only_their_pages(tmpdir):
    files = tools.split(linked_pages(tmpdir.join('a.pdf')), str(tmpdir.join('out')), 2)
    assert [secret_pages(name) for name in files] == [{1, 2}, {3, 4}]


@pytest.mark.parametrize('text', ['', 'x', '0', '6', '3-1', '2-', '1,,2', '4-99999999999'])
def test_bad_page_ranges(text):
    with pytest.raises(ValueError):
        tools.parse_pages(text, 5)


def test_page_ranges():
    assert tools.parse_pages('1, 3-5,4', 5) == {1, 3, 4, 5}
