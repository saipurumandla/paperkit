import pytest
from helpers import make_pdf, widths

from paperkit import tools


def test_reorder(tmpdir):
    out = str(tmpdir.join('out.pdf'))
    tools.reorder(make_pdf(tmpdir.join('a.pdf'), [101, 102, 103, 104]), out, '4, 2-3, 1')
    assert widths(out) == [104, 102, 103, 101]


@pytest.mark.parametrize(
    'order,message',
    [
        ('', 'can not read pages'),
        ('1,2', 'page 3 is missing'),
        ('1,2,3,3', 'only once'),
        ('1,2,4', 'no page 4'),
    ],
)
def test_wrong_order(tmpdir, order, message):
    with pytest.raises(ValueError) as e:
        tools.reorder(
            make_pdf(tmpdir.join('a.pdf'), [101, 102, 103]), str(tmpdir.join('out.pdf')), order
        )
    assert message in str(e.value)
