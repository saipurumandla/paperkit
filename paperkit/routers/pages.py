import json
import tempfile

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse

from paperkit import child, settings, tools
from paperkit.answers import OPEN, read_form, send_file
from paperkit.ask.client import NoModel, check_model
from paperkit.ask.private import suggest
from paperkit.catalog import TOOLS
from paperkit.files import user_message
from paperkit.pages import page
from paperkit.quick import QUICK_TOOLS
from paperkit.work import PREFIX, run_quick_tool, save_uploads, start_slow_tool

router = APIRouter()


@router.api_route('/', methods=OPEN)
def index():
    return page('index.html')


@router.post('/hidden-data/look')
def look_for_hidden_data(form=Depends(read_form)):
    with tempfile.TemporaryDirectory(prefix=PREFIX, dir=settings.FOLDER) as folder:
        files = {}
        try:
            files = save_uploads(form.uploads, folder, TOOLS['hidden_data'])
            return {'found': tools.find_hidden_data(list(files)[0])}
        except ValueError as e:
            return JSONResponse({'error': user_message(e, files)}, 400)


@router.post('/title/look')
def look_for_title(form=Depends(read_form)):
    with tempfile.TemporaryDirectory(prefix=PREFIX, dir=settings.FOLDER) as folder:
        files = {}
        try:
            files = save_uploads(form.uploads, folder, TOOLS['title'])
            return child.run(tools.look_at_names, list(files)[0])
        except ValueError as e:
            return JSONResponse({'error': user_message(e, files)}, 400)


@router.post('/redact/find')
def find_text_to_redact(form=Depends(read_form)):
    with tempfile.TemporaryDirectory(prefix=PREFIX, dir=settings.FOLDER) as folder:
        files = {}
        try:
            files = save_uploads(form.uploads, folder, TOOLS['redact'])
            found = child.run(
                tools.find_text,
                list(files)[0],
                form.fields.get('kind', ''),
                form.fields.get('text', ''),
            )
            return {'found': found}
        except ValueError as e:
            return JSONResponse({'error': user_message(e, files)}, 400)


@router.post('/redact/suggest')
def suggest_what_to_redact(form=Depends(read_form)):
    """One line of json for every part of the file, a model needs time for each."""
    folder = tempfile.TemporaryDirectory(prefix=PREFIX, dir=settings.FOLDER)
    try:
        files = save_uploads(form.uploads, folder.name, TOOLS['redact'])
    except ValueError as e:
        folder.cleanup()
        return JSONResponse({'error': str(e)}, 400)

    def lines():
        with folder:
            try:
                for part in suggest(list(files)[0]):
                    yield json.dumps(part) + '\n'
            except ValueError as e:
                yield json.dumps({'error': user_message(e, files)}) + '\n'

    # nginx would keep the lines until the end
    return StreamingResponse(
        lines(), media_type='application/x-ndjson', headers={'X-Accel-Buffering': 'no'}
    )


def find_problem(model=None):
    try:
        check_model(model)
    except NoModel as e:
        return str(e)


def add_tool(tool):
    template = f'{tool.name}.html'

    def show():
        more = {}
        if tool.model:
            more['problem'] = find_problem()
        if tool.name == 'ocr':
            more['no_vision'] = find_problem(settings.VISION_MODEL)
        return page(template, tool=tool, form={}, **more)

    def run(form=Depends(read_form)):
        try:
            if tool.name == 'password' and form.fields.pop('repeat', None) != form.fields.get(
                'password'
            ):
                raise ValueError('the two passwords are not the same')
            if tool.name in QUICK_TOOLS:
                return send_file(run_quick_tool(tool, form))
            job_id = start_slow_tool(tool, form)
        except ValueError as e:
            return page(template, 400, tool=tool, form=form.fields, error=e)
        return RedirectResponse(f'/job/{job_id}', 303)

    router.add_api_route(tool.url, show, methods=OPEN)
    router.add_api_route(tool.url, run, methods=['POST'])


for tool in TOOLS.values():
    add_tool(tool)
