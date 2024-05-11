from helpers import make_pdf, widths

from paperkit import tools


def test_merge_keeps_order(tmpdir):
    a = make_pdf(tmpdir.join('a.pdf'), [101, 102])
    b = make_pdf(tmpdir.join('b.pdf'), [201])
    out = str(tmpdir.join('out.pdf'))
    tools.merge([b, a], out)
    assert widths(out) == [201, 101, 102]


def test_merge_same_file_twice(tmpdir):
    a = make_pdf(tmpdir.join('a.pdf'), [101, 102])
    out = str(tmpdir.join('out.pdf'))
    tools.merge([a, a], out)
    assert widths(out) == [101, 102, 101, 102]
