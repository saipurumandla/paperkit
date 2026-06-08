"""Real tools one after another in the real worker."""

import os
import time

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from test_images import make_image
from test_office import make_odt
from test_worker import wait_for, worker  # noqa: F401
from test_workflows import run, send, text

from paperkit import jobs
from paperkit.catalog import TOOLS

OPTIONS = {
    'fill': {'values': '{"name": "Anna"}'},
    'redact': {'find': 'email'},
    'remove': {'pages': '2'},
    'reorder': {'order': '2,1'},
    'crop': {'top': 5},
    'watermark': {'text': 'copy'},
    'title': {'title': 'House rules'},
}
PDF_TOOLS = [
    tool
    for tool in TOOLS.values()
    if tool.in_workflows and tool.kind == 'pdf' and tool.least == 1 and not tool.model
]


def make_everything(path, picture):
    """Text, a table with lines, a photo, a form field and a page without text."""
    c = Canvas(str(path), pagesize=A4)
    c.drawString(60, 780, 'Write to anna@example.org about the rent')
    c.grid([60, 160, 260], [650, 680, 710])
    for row, words in enumerate([('Rent', '900'), ('Water', '30')]):
        for column, word in enumerate(words):
            c.drawString(70 + 100 * column, 690 - 30 * row, word)
    c.acroForm.textfield(name='name', x=60, y=560, width=200, height=20)
    c.showPage()
    c.drawImage(ImageReader(picture), 0, 0, *A4)
    c.showPage()
    c.save()
    return str(path)


@pytest.fixture
def everything(tmpdir):
    picture = make_image(tmpdir.join('photo.png'), (600, 850))
    return make_everything(tmpdir.join('all.pdf'), picture)


def finish(client, *args):
    r = send(client, *args)
    assert r.status_code == 202
    job = wait_for(r.headers['Location'].split('/')[-1], ['done', 'failed'])
    return client.get(f'/api/jobs/{job["id"]}').json()


@pytest.mark.parametrize('tool', PDF_TOOLS, ids=lambda tool: tool.name)
def test_every_tool_after_another(client, worker, everything, tool):  # noqa: F811
    steps = [('page_numbers', {}), (tool.name, OPTIONS.get(tool.name, {}))]
    if tool.gives == 'pdf':
        steps.append(('hidden_data', {}))
    job = finish(client, text(*steps), everything)
    assert job.get('error') is None
    assert [step['state'] for step in job['steps']] == ['done'] * len(steps)
    start = {'pdf': b'%PDF-', 'md': b'Write to'}.get(tool.gives, b'PK')
    assert client.get(job['file']).content.startswith(start)


def test_letter_to_redacted_pictures(client, worker, tmpdir):  # noqa: F811
    steps = [
        ('office', {}),
        ('redact', {'find': 'text', 'text': 'hello'}),
        ('watermark', {'text': 'copy'}),
        ('pdf_to_jpg', {'dpi': 75}),
    ]
    job = finish(client, text(*steps), make_odt(tmpdir.join('a.odt')))
    assert job.get('error') is None
    assert client.get(job['file']).content[:2] in (b'PK', b'\xff\xd8')


def test_cancel_between_steps(client, worker, everything, monkeypatch):  # noqa: F811
    r = send(client, text(('rotate', {}), *[('ocr', {})] * 11), everything)
    job_id = r.headers['Location'].split('/')[-1]
    wait_for(job_id, ['running'])
    folder = jobs.find(job_id)['folder']
    client.delete(f'/api/jobs/{job_id}')
    end = time.time() + 20
    while os.path.exists(folder) and time.time() < end:
        time.sleep(0.1)
    assert not os.path.exists(folder)
    assert jobs.find(job_id)['state'] == 'canceled'
    assert client.get(f'/job/{job_id}/step/1').status_code == 404


def test_nothing_is_saved_when_a_late_step_is_wrong(client, queue, everything):
    r = send(client, text(('rotate', {}), ('rotate', {}), ('rotate', {'angle': 7})), everything)
    assert r.status_code == 400
    assert not list(jobs.connection.scan_iter('paperkit:job:*'))


def test_the_upload_is_not_changed(client, queue, everything):
    with open(everything, 'rb') as f:
        before = f.read()
    job = run(client, text(('remove', {'pages': '1'}), ('rotate', {})), everything)
    folder = jobs.find(job['id'])['folder']
    uploads = [name for name in os.listdir(folder) if os.path.isfile(os.path.join(folder, name))]
    with open(os.path.join(folder, uploads[0]), 'rb') as f:
        assert (len(uploads), f.read()) == (1, before)


def test_names_in_every_kind_of_tool():
    # a new tool has to say if it can be in a workflow
    left_out = {tool.name for tool in TOOLS.values() if not tool.in_workflows}
    assert left_out == {
        'sign',
        'password',
        'unlock',
        'compare',
        'signatures',
        'accessibility',
        'invoices',
    }
