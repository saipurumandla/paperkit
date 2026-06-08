import os

from fastapi.responses import HTMLResponse
from jinja2 import Environment, FileSystemLoader

from paperkit import settings, tools
from paperkit.catalog import GROUPS
from paperkit.options import LANGUAGES

templates = Environment(
    loader=FileSystemLoader(os.path.join(os.path.dirname(__file__), 'templates')), autoescape=True
)
# without this the options of a tool are sorted by name
templates.policies['json.dumps_kwargs'] = {'sort_keys': False}
templates.globals['groups'] = GROUPS
templates.globals['languages'] = LANGUAGES
templates.globals['ocr_languages'] = tools.ocr_languages


def page(template, status=200, headers=None, **values):
    text = templates.get_template(template).render(keep_hours=settings.KEEP_HOURS, **values)
    return HTMLResponse(text, status, headers)


def problem(title, text, status, headers=None):
    return page('problem.html', status, headers, title=title, text=text)
