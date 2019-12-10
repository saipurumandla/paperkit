import zipfile

from paperkit.files import zip_with_names


def test_same_name_two_times(tmpdir):
    path = tmpdir.join('x')
    path.write('x')
    output = str(tmpdir.join('out.zip'))
    zip_with_names([str(path)] * 4, output, ['a.pdf', 'A.pdf', '../a.pdf', '???'])
    assert zipfile.ZipFile(output).namelist() == ['a.pdf', 'A-2.pdf', 'a-3.pdf', 'file.pdf']
