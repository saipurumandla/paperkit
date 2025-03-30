import logging
import os
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Form, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from redis.exceptions import ConnectionError as RedisDown
from starlette.exceptions import HTTPException as AnyHTTPException

from paperkit import jobs, settings
from paperkit.answers import read_form, send_file
from paperkit.ask.client import NoModel, check_model
from paperkit.ask.suggest import suggest_steps
from paperkit.catalog import TOOLS
from paperkit.middleware import TooBig
from paperkit.options import defaults
from paperkit.quick import QUICK_TOOLS
from paperkit.routers.jobs import find_step_result
from paperkit.work import run_quick_tool, start_slow_tool, start_workflow

log = logging.getLogger('paperkit')


class ToolInfo(BaseModel):
    name: str
    title: str
    text: str
    files: str | None
    many_files: bool
    options: dict[str, str]
    options_schema: dict[str, Any]
    extra_files: list[str]
    slow: bool


class ToolList(BaseModel):
    tools: list[ToolInfo]


class StepInfo(BaseModel):
    title: str
    state: str
    progress: str
    seconds: float | None = None
    pages: int | None = None
    size: int | None = None
    file: str | None = None


class JobInfo(BaseModel):
    id: str
    state: str
    progress: str
    error: str | None = None
    file: str | None = None
    steps: list[StepInfo] | None = None
    files: list[StepInfo] | None = None


class Suggestion(BaseModel):
    steps: list[dict[str, Any]]
    not_possible: str


class ModelInfo(BaseModel):
    model: str
    ready: bool
    problem: str | None = None


def error(status, text, headers=None):
    return JSONResponse({'error': text}, status, headers)


# the pages of fastapi load their scripts from another server
api = FastAPI(title='paperkit', docs_url=None, redoc_url=None)


def job_info(job_id):
    job = jobs.find(job_id)
    if job is None:
        raise HTTPException(404)
    info = JobInfo(id=job_id, state=job['state'], progress=job['progress'])
    if job['error']:
        info.error = job['error']
    if job['state'] == 'done':
        info.file = f'/api/jobs/{job_id}/file'
    if job['steps']:
        steps = [StepInfo(**step) for step in job['steps']]
        for number, step in enumerate(steps, 1):
            if step.state == 'done':
                step.file = f'/api/jobs/{job_id}/steps/{number}/file'
        if job['unit'] == 'file':
            info.files = steps
        else:
            info.steps = steps
    return info


def started(job_id):
    return JSONResponse(
        job_info(job_id).model_dump(exclude_none=True), 202, {'Location': f'/api/jobs/{job_id}'}
    )


@api.get('/tools', response_model=ToolList)
def list_tools():
    return ToolList(
        tools=[
            ToolInfo(
                name=tool.name.replace('_', '-'),
                title=tool.title,
                text=tool.text,
                files=tool.kind,
                many_files=tool.many,
                options=defaults(tool.options),
                options_schema=tool.options.model_json_schema(),
                extra_files=tool.extra,
                slow=tool.name not in QUICK_TOOLS,
            )
            for tool in TOOLS.values()
        ]
    )


@api.post('/tools/{name}')
def run_tool(name: str, form=Depends(read_form)):
    tool = TOOLS.get(name.replace('-', '_'))
    if tool is None:
        raise HTTPException(404, 'there is no tool with this name')
    try:
        if tool.name in QUICK_TOOLS:
            return send_file(run_quick_tool(tool, form))
        job_id = start_slow_tool(tool, form)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return started(job_id)


@api.post('/workflows')
def run_workflow(form=Depends(read_form)):
    try:
        return started(start_workflow(form))
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.post('/workflows/suggest', response_model=Suggestion)
def suggest_workflow(wish: Annotated[str, Form()] = ''):
    try:
        return suggest_steps(wish)
    except ValueError as e:
        raise HTTPException(400, str(e))


@api.get('/model', response_model=ModelInfo, response_model_exclude_none=True)
def show_model():
    try:
        check_model()
    except NoModel as e:
        return ModelInfo(model=settings.MODEL, ready=False, problem=str(e))
    return ModelInfo(model=settings.MODEL, ready=True)


@api.get('/jobs/{job_id}', response_model=JobInfo, response_model_exclude_none=True)
def show_job(job_id: str):
    return job_info(job_id)


@api.delete('/jobs/{job_id}', response_model=JobInfo, response_model_exclude_none=True)
def cancel_job(job_id: str):
    jobs.cancel(job_id)
    return job_info(job_id)


@api.get('/jobs/{job_id}/file')
def job_file(job_id: str):
    job = jobs.find(job_id)
    if job is None or job['state'] != 'done' or not os.path.exists(job['result']):
        raise HTTPException(404)
    return send_file(job['result'])


@api.get('/jobs/{job_id}/steps/{number}/file')
def step_file(job_id: str, number: int):
    return send_file(find_step_result(jobs.find(job_id), number))


@api.exception_handler(AnyHTTPException)
def http_error(request, e):
    texts = {
        'Not Found': 'nothing here',
        'Method Not Allowed': f'{request.method} does not work here',
    }
    return error(e.status_code, texts.get(e.detail, e.detail), getattr(e, 'headers', None))


@api.exception_handler(TooBig)
def too_big(request, e):
    return error(413, f'all files together can have {settings.MAX_MB} MB')


@api.exception_handler(RedisDown)
def redis_down(request, e):
    log.error('cant reach redis: %s', e)
    return error(503, 'slow tools are switched off now, try later')


@api.exception_handler(Exception)
def broken(request, e):
    return error(500, jobs.BROKEN)
