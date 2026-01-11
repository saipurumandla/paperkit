import os
from io import BytesIO
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Path, Query
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response

from paperkit import jobs
from paperkit.answers import OPEN, send_file
from paperkit.catalog import TOOLS, WORKFLOW
from paperkit.pages import page
from paperkit.tools import Table, save_tables
from paperkit.views import load_view
from paperkit.work import start_again

EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
MOST_ROWS = 25

router = APIRouter(prefix='/job/{job_id}')


def find_result(job):
    if job is None or job['state'] != 'done' or not os.path.exists(job['result']):
        raise HTTPException(404)
    return job['result']


def find_step_result(job, number):
    steps = job['steps'] if job else []
    result = steps[number - 1].get('result', '') if 1 <= number <= len(steps) else ''
    if not os.path.exists(result):
        raise HTTPException(404)
    return result


def load_tables(job):
    return [Table(**saved) for saved in load_view(job['folder'])]


@router.api_route('', methods=OPEN)
def show_job(job_id: str):
    job = jobs.find(job_id)
    if job is None:
        raise HTTPException(404)
    size = os.path.getsize(find_result(job)) if job['state'] == 'done' else 0
    if size and job['tool'] == 'tables':
        return page(
            'view_tables.html',
            job=job,
            tool=TOOLS['tables'],
            tables=load_tables(job),
            most_rows=MOST_ROWS,
        )
    if size and job['tool'] == 'compare':
        view = load_view(job['folder'])
        template = 'view_compare.html' if 'changes' in view else 'view_compare_pages.html'
        return page(template, job=job, tool=TOOLS['compare'], **view)
    if size and job['tool'] == 'ask':
        view = load_view(job['folder'])
        return page('view_ask.html', job=job, tool=TOOLS['ask'], **view)
    if size and job['tool'] == 'markdown':
        view = load_view(job['folder'])
        return page('view_markdown.html', job=job, tool=TOOLS['markdown'], **view)
    if size and job['tool'] == 'translate':
        view = load_view(job['folder'])
        return page('view_translate.html', job=job, tool=TOOLS['translate'], **view)
    if size and job['tool'] == 'summary':
        view = load_view(job['folder'])
        numbers = sorted({point['page'] for point in view['points']})
        return page('view_summary.html', job=job, tool=TOOLS['summary'], numbers=numbers, **view)
    view = load_view(job['folder']) if size and job['tool'] == 'pdfa' else {}
    return page(
        'view_pdfa.html' if view else 'job.html',
        job=job,
        tool=TOOLS.get(job['tool'], WORKFLOW),
        size=size,
        filename=os.path.basename(job['result']),
        **view,
    )


@router.api_route('/state', methods=OPEN)
def job_state(job_id: str):
    job = jobs.find(job_id)
    if job is None:
        return JSONResponse({'state': 'gone'}, 404)
    steps = [{'state': step['state'], 'progress': step['progress']} for step in job['steps']]
    return {'state': job['state'], 'progress': job['progress'], 'steps': steps}


@router.post('/cancel')
def cancel_job(job_id: str):
    jobs.cancel(job_id)
    return RedirectResponse(f'/job/{job_id}', 303)


@router.api_route('/file', methods=OPEN)
def job_file(job_id: str):
    return send_file(find_result(jobs.find(job_id)))


@router.api_route('/step/{number}', methods=OPEN)
def step_file(job_id: str, number: int):
    return send_file(find_step_result(jobs.find(job_id), number))


@router.api_route('/tables', methods=OPEN)
def chosen_tables(job_id: str, table: Annotated[list[int], Query()] = []):
    job = jobs.find(job_id)
    find_result(job)
    if job['tool'] != 'tables':
        raise HTTPException(404)
    if not table:
        raise HTTPException(400, 'choose at least one table')
    chosen = [one for number, one in enumerate(load_tables(job), 1) if number in table]
    if not chosen:
        raise HTTPException(404)
    book = BytesIO()
    save_tables(chosen, book)
    return Response(
        book.getvalue(),
        media_type=EXCEL,
        headers={'Content-Disposition': 'attachment; filename="tables.xlsx"'},
    )


@router.api_route('/picture/{name}', methods=OPEN)
def picture(job_id: str, name: Annotated[str, Path(pattern=r'^[a-z]+-\d+\.jpg$')]):
    job = jobs.find(job_id)
    find_result(job)
    path = os.path.join(job['folder'], 'pictures', name)
    if not os.path.exists(path):
        raise HTTPException(404)
    return FileResponse(path)


@router.post('/ask')
def ask_again(job_id: str, question: Annotated[str, Form()]):
    """The file is still here, so nobody has to send it again."""
    job = jobs.find(job_id)
    find_result(job)
    if job['tool'] != 'ask':
        raise HTTPException(404)
    try:
        new_id = start_again(job, {'question': question})
    except ValueError as e:
        raise HTTPException(400, str(e))
    return RedirectResponse(f'/job/{new_id}', 303)
