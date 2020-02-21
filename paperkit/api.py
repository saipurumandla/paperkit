import os

from flask import Blueprint, abort, jsonify, request, send_file, url_for

from paperkit import jobs
from paperkit.catalog import TOOLS
from paperkit.quick import QUICK_TOOLS
from paperkit.work import run_quick_tool, start_slow_tool

api = Blueprint('api', __name__)


def describe(tool):
    return {
        'name': tool.name.replace('_', '-'),
        'title': tool.title,
        'text': tool.text,
        'files': tool.kind,
        'many_files': tool.many,
        'options': tool.options,
        'slow': tool.name not in QUICK_TOOLS,
    }


def describe_job(job_id):
    job = jobs.find(job_id)
    if job is None:
        abort(404)
    answer = {'id': job_id, 'state': job['state'], 'progress': job['progress']}
    if job['error']:
        answer['error'] = job['error']
    if job['state'] == 'done':
        answer['file'] = url_for('api.job_file', job_id=job_id)
    return answer


@api.route('/tools')
def list_tools():
    return jsonify(tools=[describe(tool) for tool in TOOLS.values()])


@api.route('/tools/<name>', methods=['POST'])
def run_tool(name):
    tool = TOOLS.get(name.replace('-', '_'))
    if tool is None:
        return jsonify(error='there is no tool with this name'), 404
    uploads = request.files.getlist('files')
    try:
        unknown = [option for option in request.form if option not in tool.options]
        if unknown:
            raise ValueError(f'{unknown[0]} is not an option of {name}')
        if tool.name in QUICK_TOOLS:
            return send_file(run_quick_tool(tool, uploads, request.form), as_attachment=True)
        job_id = start_slow_tool(tool, uploads, request.form)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return jsonify(describe_job(job_id)), 202, {'Location': url_for('api.job', job_id=job_id)}


@api.route('/jobs/<job_id>')
def job(job_id):
    return jsonify(describe_job(job_id))


@api.route('/jobs/<job_id>', methods=['DELETE'])
def cancel_job(job_id):
    jobs.cancel(job_id)
    return jsonify(describe_job(job_id))


@api.route('/jobs/<job_id>/file')
def job_file(job_id):
    job = jobs.find(job_id)
    if job is None or job['state'] != 'done' or not os.path.exists(job['result']):
        abort(404)
    return send_file(job['result'], as_attachment=True, cache_timeout=0)


@api.errorhandler(405)
def wrong_method(e):
    return jsonify(error=f'{request.method} does not work here'), 405


@api.errorhandler(500)
def broken(e):
    return jsonify(error=jobs.BROKEN), 500
