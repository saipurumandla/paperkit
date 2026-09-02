from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse

from paperkit import tools
from paperkit.answers import OPEN, read_form
from paperkit.catalog import GROUPS, WORKFLOW
from paperkit.pages import page
from paperkit.work import start_workflow

router = APIRouter(prefix=WORKFLOW.url)


def describe(tool):
    """What the page needs to draw the fields of a step."""
    schema = tool.options.model_json_schema()
    if tool.name == 'ocr':
        schema['properties']['language']['enum'] = list(tools.ocr_languages())
    return {
        'name': tool.name,
        'title': tool.title,
        'kind': tool.kind,
        'many': tool.many,
        'least': tool.least,
        'gives': 'pdf' if tool.only_looks else tool.gives,
        'fields': schema['properties'],
        'required': tool.required,
    }


def show(status=200, **values):
    groups = [
        (name, [describe(tool) for tool in group if tool.in_workflows]) for name, group in GROUPS
    ]
    return page('workflow.html', status, tool=WORKFLOW, step_groups=groups, **values)


@router.api_route('', methods=OPEN)
def show_workflow():
    return show(form={})


@router.post('')
def run_workflow(form=Depends(read_form)):
    try:
        job_id = start_workflow(form)
    except ValueError as e:
        return show(400, form=form.fields, error=e)
    return RedirectResponse(f'/job/{job_id}', 303)
