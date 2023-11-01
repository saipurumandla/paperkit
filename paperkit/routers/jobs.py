import os

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse

from paperkit import jobs
from paperkit.answers import OPEN, send_file
from paperkit.catalog import TOOLS, WORKFLOW
from paperkit.pages import page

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


@router.api_route('', methods=OPEN)
def show_job(job_id: str):
    job = jobs.find(job_id)
    if job is None:
        raise HTTPException(404)
    size = os.path.getsize(find_result(job)) if job['state'] == 'done' else 0
    return page('job.html', job=job, tool=TOOLS.get(job['tool'], WORKFLOW), size=size,
                filename=os.path.basename(job['result']))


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
