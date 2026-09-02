import os
import shutil
import time
from collections.abc import Callable
from typing import Any

from paperkit.files import user_message, zip_with_names
from paperkit.options import Options
from paperkit.quick import QUICK_TOOLS
from paperkit.slow import SLOW_TOOLS
from paperkit.tools import open_pdf
from paperkit.tools.common import NothingToDo, Progress
from paperkit.workflows.model import Step, Workflow

# path -> name for the user
Files = dict[str, str]
Report = dict[str, Any]


def run_tool(
    name: str, options: Options, files: Files, folder: str, progress: Progress = lambda *done: None
) -> str:
    try:
        if name in QUICK_TOOLS:
            return QUICK_TOOLS[name](files, folder, options)
        return SLOW_TOOLS[name](files, folder, options, progress)
    except NothingToDo:
        raise
    except ValueError as e:
        raise ValueError(user_message(e, files))


def run_step(step: Step, files: Files, folder: str, progress: Progress) -> str:
    return run_tool(step.find_tool().name, step.read_options(), files, folder, progress)


def describe(output: str) -> Report:
    pages = len(open_pdf(output).pages) if output.endswith('.pdf') else 0
    return {'state': 'done', 'result': output, 'size': os.path.getsize(output), 'pages': pages}


def new_report(step: Step) -> Report:
    chosen = ', '.join(str(value) for value in step.options.values())
    return {
        'title': step.find_tool().title,
        'chosen': chosen[:100],
        'state': 'waiting',
        'progress': '',
    }


def run_workflow(
    files: Files, folder: str, workflow: Workflow, show: Callable[[list[Report]], None]
) -> str:
    """Stops at the first step that fails. Show gets all reports when something changes."""
    upload = list(files.values())[0] if files else 'page.pdf'
    reports = [new_report(step) for step in workflow.steps]
    result = ''
    for number, (step, report) in enumerate(zip(workflow.steps, reports), 1):

        def progress(done: int, total: int) -> None:
            report['progress'] = f'{done}/{total}'
            show(reports)

        report['state'] = 'running'
        show(reports)
        start = time.monotonic()
        place = os.path.join(folder, f'step-{number}')
        os.mkdir(place)
        try:
            try:
                output = run_step(step, files, place, progress)
            except NothingToDo:
                # a scan that is straight already must not stop the other steps
                output = shutil.copy(list(files)[0], os.path.join(place, 'document.pdf'))
                report['chosen'] = 'nothing to do'
            if step.find_tool().only_looks:
                report['report'] = step.find_tool().name
                result = result or output
            else:
                files, result = {output: upload}, output
            report.update(describe(output), seconds=round(time.monotonic() - start, 1))
        except Exception as e:
            report['state'] = 'failed'
            show(reports)
            if isinstance(e, ValueError):
                raise ValueError(f'step {number}, {report["title"]}: {e}')
            raise
        show(reports)
    return result


def run_on_many(
    files: Files, folder: str, workflow: Workflow, show: Callable[[list[Report]], None]
) -> str:
    """Every file goes alone through all steps. A bad one does not stop the others."""
    reports = [
        {'title': name, 'chosen': '', 'state': 'waiting', 'progress': ''} for name in files.values()
    ]
    results = []
    for number, (path, report) in enumerate(zip(files, reports), 1):
        looks = {}

        def show_steps(steps: list[Report]) -> None:
            looks.update({step['report']: step['result'] for step in steps if 'report' in step})
            done = sum(step['state'] == 'done' for step in steps)
            report['progress'] = f'{done}/{len(steps)}'
            show(reports)

        report['state'] = 'running'
        show(reports)
        place = os.path.join(folder, f'file-{number}')
        os.mkdir(place)
        try:
            report.update(describe(run_workflow({path: files[path]}, place, workflow, show_steps)))
            base = os.path.splitext(report['title'])[0]
            results.append((report['result'], base + os.path.splitext(report['result'])[1]))
            results += [
                (text, f'{base}-{name}.txt')
                for name, text in looks.items()
                if text != report['result']
            ]
        except ValueError as e:
            report.update(state='failed', chosen=str(e))
        show(reports)
    if not results:
        raise ValueError('it did not work with any of the files')
    output = os.path.join(folder, 'results.zip')
    paths, names = zip(*results)
    zip_with_names(paths, output, names)
    return output
