import zipfile

import pytest

from paperkit.files import safe_name, zip_with_names


def test_same_name_two_times(tmpdir):
    path = tmpdir.join('x')
    path.write('x')
    output = str(tmpdir.join('out.zip'))
    zip_with_names([str(path)] * 4, output, ['a.pdf', 'A.pdf', '../a.pdf', '???'])
    assert zipfile.ZipFile(output).namelist() == ['a.pdf', 'A-2.pdf', 'a-3.pdf', 'file.pdf']


@pytest.mark.parametrize(
    'name,expected',
    [
        ('../../etc/pass wd.pdf', 'etc_pass_wd.pdf'),
        ('Rechnung März.pdf', 'Rechnung_Marz.pdf'),
        ('..', ''),
        ('a\x00\n"b.pdf', 'a_b.pdf'),
        ('C:\\bills\\a.pdf', 'Cbillsa.pdf'),
    ],
)
def test_safe_name(name, expected):
    assert safe_name(name) == expected
