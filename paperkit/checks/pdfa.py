import json
import re
import shutil
import subprocess
from typing import NamedTuple

from paperkit import settings

MOST_PROBLEMS = 20


class Problem(NamedTuple):
    text: str
    clause: str
    count: int
    page: int | None


class Report(NamedTuple):
    program: str
    passed: bool
    rules: int
    problems: list[Problem]


def find_page(context: str) -> int | None:
    page = re.search(r'/pages\[(\d+)\]', context)
    return int(page[1]) + 1 if page else None


def read_report(text: str) -> Report:
    report = json.loads(text)['report']
    result = report['jobs'][0]['validationResult'][0]
    details = result['details']
    problems = []
    for rule in details['ruleSummaries'][:MOST_PROBLEMS]:
        check = (rule.get('checks') or [{}])[0]
        problems.append(
            Problem(
                check.get('errorMessage') or rule['description'],
                rule['clause'],
                rule['failedChecks'],
                find_page(check.get('context', '')),
            )
        )
    version = report['buildInformation']['releaseDetails'][0]['version']
    rules = details['passedRules'] + details['failedRules']
    return Report(f'veraPDF {version}', result['compliant'], rules, problems)


def check_pdfa(name: str) -> Report | None:
    """None when veraPDF is not here or did not get to an end."""
    if not shutil.which('verapdf'):
        return None
    args = ['verapdf', '--format', 'json', '--flavour', '2b', '--loglevel', '0']
    try:
        done = subprocess.run(
            [*args, '--maxfailuresdisplayed', '1', name],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=settings.PROGRAM_SECONDS,
        )
        return read_report(done.stdout.decode('utf-8', 'replace'))
    except (subprocess.TimeoutExpired, ValueError, LookupError):
        return None
