import json
import zipfile
from io import BytesIO

import pytest
from helpers import make_pdf, widths
from pypdf import PdfReader
from test_images import make_image
from test_jobs import work

from paperkit import jobs
from paperkit.slow import SLOW_TOOLS
from paperkit.workflows.model import read_workflow


def text(*steps):
    return json.dumps({'steps': [{'tool': tool, 'options': options} for tool, options in steps]})


def send(client, workflow, *paths, url='/api/workflows'):
    files = []
    for number, path in enumerate(paths, 1):
        with open(path, 'rb') as f:
            files.append(('files', (f'bill{number}.pdf', f.read())))
    return client.post(url, data={'workflow': workflow}, files=files, follow_redirects=False)


def run(client, workflow, *paths):
    r = send(client, workflow, *paths)
    assert r.status_code == 202
    work()
    return client.get(r.headers['Location']).json()


@pytest.fixture
def four(tmpdir):
    return make_pdf(tmpdir.join('four.pdf'), [101, 102, 103, 104])


def test_output_goes_into_next_tool(client, queue, four):
    job = run(
        client,
        text(
            ('remove', {'pages': '1'}), ('reorder', {'order': '3,1,2'}), ('rotate', {'pages': '1'})
        ),
        four,
    )
    result = BytesIO(client.get(job['file']).content)
    assert (job['state'], job['progress']) == ('done', '3/3')
    assert widths(result) == [104, 102, 103]
    assert [page.rotation for page in PdfReader(result).pages] == [90, 0, 0]


def test_every_step_has_a_result(client, queue, four):
    job = run(
        client, text(('remove', {'pages': '1'}), ('remove', {'pages': '1'}), ('split', {})), four
    )
    assert [(step['title'], step['state'], step['pages']) for step in job['steps']] == [
        ('Remove pages', 'done', 3),
        ('Remove pages', 'done', 2),
        ('Split', 'done', 0),
    ]
    assert widths(BytesIO(client.get(job['steps'][0]['file']).content)) == [102, 103, 104]
    page = client.get(f'/job/{job["id"]}').text
    assert f'<a href="/job/{job["id"]}/step/1">3 pages</a>' in page
    assert widths(BytesIO(client.get(f'/job/{job["id"]}/step/2').content)) == [103, 104]
    for number in ('0', '4', '-1', 'x'):
        assert client.get(f'/job/{job["id"]}/step/{number}').status_code in (404, 422)
    assert client.get('/job/nothing/step/1').status_code == 404


def test_stops_at_first_failed_step(client, queue, four):
    job = run(
        client, text(('remove', {'pages': '1'}), ('remove', {'pages': '4'}), ('rotate', {})), four
    )
    assert job['error'] == 'step 2, Remove pages: no page 4, the file has 3'
    assert [step['state'] for step in job['steps']] == ['done', 'failed', 'waiting']
    assert (job['state'], 'file' in job) == ('failed', False)
    assert widths(BytesIO(client.get(job['steps'][0]['file']).content)) == [102, 103, 104]
    assert 'file' not in job['steps'][1]
    page = client.get(f'/job/{job["id"]}').text
    assert page.count('not done') == 1 and 'take their files' in page


def test_step_with_nothing_to_do(client, queue, four):
    job = run(client, text(('ocr', {}), ('remove', {'pages': '1'}), ('compress', {})), four)
    assert [(step['state'], step['pages']) for step in job['steps']] == [
        ('done', 4),
        ('done', 3),
        ('done', 3),
    ]
    assert client.get(f'/job/{job["id"]}').text.count('<span>nothing to do</span>') == 2
    assert job['state'] == 'done'
    assert widths(BytesIO(client.get(job['file']).content)) == [102, 103, 104]


def test_broken_step(client, queue, four, monkeypatch):
    monkeypatch.setitem(SLOW_TOOLS, 'compress', lambda *args: 1 / 0)
    job = run(client, text(('rotate', {}), ('compress', {}), ('rotate', {})), four)
    assert (job['state'], job['error']) == ('failed', jobs.BROKEN)
    assert [step['state'] for step in job['steps']] == ['done', 'failed', 'waiting']


def test_many_files(client, queue, tmpdir, four):
    two = make_pdf(tmpdir.join('two.pdf'), [201, 202])
    job = run(client, text(('remove', {'pages': '1'}), ('remove', {'pages': '2'})), four, two, four)
    assert (job['state'], job['progress']) == ('done', '3/3')
    assert [(file['title'], file['state']) for file in job['files']] == [
        ('bill1.pdf', 'done'),
        ('bill2.pdf', 'failed'),
        ('bill3.pdf', 'done'),
    ]
    z = zipfile.ZipFile(BytesIO(client.get(job['file']).content))
    assert z.namelist() == ['bill1.pdf', 'bill3.pdf']
    assert widths(BytesIO(z.read('bill1.pdf'))) == [102, 104]
    assert widths(BytesIO(client.get(job['files'][2]['file']).content)) == [102, 104]
    page = client.get(f'/job/{job["id"]}').text
    assert 'step 2, Remove pages: no page 2, the file has 1' in page
    assert '1 of 3 files did not work' in page


def test_no_file_works(client, queue, four):
    job = run(client, text(('remove', {'pages': '9'})), four, four)
    assert (job['state'], job['error']) == ('failed', 'it did not work with any of the files')


def test_too_many_files(client, four, monkeypatch):
    monkeypatch.setattr('paperkit.work.MOST_FILES', 1)
    r = send(client, text(('rotate', {})), four, four)
    assert (r.status_code, r.json()['error']) == (400, 'a workflow can have 1 files')


def test_error_has_the_name_of_the_upload(client, queue, tmpdir):
    path = tmpdir.join('a.pdf')
    path.write_binary(b'%PDF-1.4 cut')
    job = run(client, text(('rotate', {}), ('split', {})), str(path))
    assert job['error'].startswith('step 1, Rotate: can not read bill1.pdf')


def test_first_step_can_have_many_files(client, queue, tmpdir, four):
    two = make_pdf(tmpdir.join('two.pdf'), [201, 202])
    job = run(client, text(('merge', {}), ('remove', {'pages': '2-4'})), four, two)
    assert widths(BytesIO(client.get(job['file']).content)) == [101, 201, 202]


def test_last_step_can_give_a_zip(client, queue, four):
    job = run(client, text(('remove', {'pages': '1'}), ('split', {'pages': 2})), four)
    names = zipfile.ZipFile(BytesIO(client.get(job['file']).content)).namelist()
    assert names == ['bill1-1.pdf', 'bill1-2.pdf']


def test_begin_with_images(client, queue, tmpdir):
    path = make_image(tmpdir.join('a.png'), (100, 50))
    job = run(client, text(('images-to-pdf', {}), ('rotate', {})), path)
    assert job['state'] == 'done'


@pytest.mark.parametrize(
    'steps,message',
    [
        ([('split', {}), ('rotate', {})], 'Split makes no pdf, so it can only be the last step'),
        ([('rotate', {}), ('merge', {})], 'Merge can only be the first step'),
        ([('rotate', {}), ('office', {})], 'Office to pdf can only be the first step'),
        ([('rotate', {}), ('shell', {})], 'step 2: there is no tool with the name "shell"'),
        ([('../../etc', {})], 'step 1: there is no tool with the name "../../etc"'),
        ([('workflow', {})], 'step 1: there is no tool with the name "workflow"'),
        ([('rotate', {'angle': 45})], 'step 1: angle must be 90, 180 or 270'),
        ([('rotate', {'output': '/etc/passwd'})], 'step 1: output is not an option of this tool'),
        (
            [('password', {'password': 'blue7'})],
            'step 1: Add a password needs a password or a key and does not work in a workflow',
        ),
        ([('sign', {})], 'step 1: Sign needs a password or a key and does not work in a workflow'),
        ([('rotate', {})] * 13, 'a workflow can have 12 steps'),
    ],
)
def test_wrong_workflow(steps, message):
    with pytest.raises(ValueError) as e:
        read_workflow(text(*steps))
    assert str(e.value) == message


def test_workflow_file_from_the_page():
    body = '{"name": "Monthly bills", "steps": [{"tool": "images_to_pdf", "options": {}}]}'
    assert read_workflow(body).steps[0].find_tool().name == 'images_to_pdf'


@pytest.mark.parametrize(
    'body',
    [
        '',
        'x',
        '[]',
        '{}',
        '{"steps": []}',
        '{"steps": ["rotate"]}',
        '{"steps": [{"tool": "rotate", "run": "ls"}]}',
        '{"steps": [{"tool": "rotate"}], "folder": "/"}',
    ],
)
def test_not_a_workflow(client, four, body):
    r = send(client, body, four)
    assert r.status_code == 400
    assert r.json()['error'].startswith('a workflow is json')


def test_workflow_page(client, queue, four):
    page = client.get('/workflow').text
    assert '<option value="rotate">' in page
    assert '<option value="password">' not in page
    r = send(client, text(('rotate', {})), four, url='/workflow')
    assert r.status_code == 303
    assert 'Waiting' in client.get(r.headers['Location']).text
    r = send(client, text(('rotate', {'angle': 1})), four, url='/workflow')
    assert r.status_code == 400
    assert 'step 1: angle must be' in r.text
    assert '&#34;angle&#34;: 1' in r.text


def test_check_passes_the_file_on(client, queue, four):
    job = run(
        client,
        text(('remove', {'pages': '1'}), ('signatures', {}), ('remove', {'pages': '1'})),
        four,
    )
    assert widths(BytesIO(client.get(job['file']).content)) == [103, 104]
    assert client.get(job['steps'][1]['file']).text.startswith('No signature found')
    assert '>Report</a>' in client.get(f'/job/{job["id"]}').text


@pytest.mark.parametrize('check_first', [True, False])
def test_result_is_the_pdf_and_not_the_report(client, queue, four, check_first):
    steps = [('accessibility', {}), ('remove', {'pages': '1'})]
    job = run(client, text(*(steps if check_first else steps[::-1])), four)
    assert widths(BytesIO(client.get(job['file']).content)) == [102, 103, 104]


def test_only_a_check(client, queue, four):
    job = run(client, text(('signatures', {})), four)
    assert client.get(job['file']).text.startswith('No signature found')


def test_reports_of_many_files(client, queue, four):
    job = run(client, text(('remove', {'pages': '1'}), ('signatures', {})), four, four)
    with zipfile.ZipFile(BytesIO(client.get(job['file']).content)) as z:
        assert sorted(z.namelist()) == [
            *('bill1-signatures.txt', 'bill1.pdf'),
            *('bill2-signatures.txt', 'bill2.pdf'),
        ]
    job = run(client, text(('signatures', {})), four, four)
    with zipfile.ZipFile(BytesIO(client.get(job['file']).content)) as z:
        assert sorted(z.namelist()) == ['bill1.txt', 'bill2.txt']


def test_nothing_after_invoices(client, queue, four):
    r = send(client, text(('invoices', {}), ('rotate', {})), four)
    assert (r.status_code, 'only be the last step' in r.json()['error']) == (400, True)
