import os

import pytest
from helpers import make_pdf, widths

from paperkit import tools


@pytest.fixture
def two(tmpdir):
    return make_pdf(tmpdir.join('two.pdf'), [101, 102])


@pytest.mark.parametrize(
    'run',
    [
        lambda name, out: tools.merge([name, name], out),
        lambda name, out: tools.rotate(name, out, 90),
        lambda name, out: tools.remove(name, out, '1'),
    ],
)
def test_input_stays_untouched(two, run):
    with pytest.raises(ValueError):
        run(two, two)
    assert widths(two) == [101, 102]


def test_input_over_a_link(tmpdir, two):
    link = str(tmpdir.join('link.pdf'))
    os.symlink(two, link)
    with pytest.raises(ValueError):
        tools.remove(two, link, '1')


def test_other_file_can_be_replaced(tmpdir, two):
    out = make_pdf(tmpdir.join('old.pdf'), [500])
    tools.remove(two, out, '1')
    assert widths(out) == [102]
