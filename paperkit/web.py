import os
import tempfile

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, url_for
from redis.exceptions import ConnectionError as RedisDown
from werkzeug.middleware.proxy_fix import ProxyFix

from paperkit import jobs, log, settings, tools
from paperkit.catalog import GROUPS, TOOLS
from paperkit.files import user_message
from paperkit.limits import seconds_to_wait
from paperkit.quick import QUICK_TOOLS
from paperkit.work import PREFIX, Upload, run_quick_tool, save_uploads, start_slow_tool

log.setup()
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = settings.MAX_MB * 1024 * 1024
if settings.PROXIES:
    # only then the address header comes from our own proxy
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=settings.PROXIES, x_proto=0)


@app.context_processor
def for_templates():
    return {'keep_hours': settings.KEEP_HOURS, 'tool': TOOLS.get(request.endpoint)}


@app.before_request
def limit_requests():
    seconds = seconds_to_wait(request.remote_addr) if request.method == 'POST' else 0
    if not seconds:
        return None
    answer = render_template('too_fast.html', seconds=seconds)
    return answer, 429, {'Retry-After': str(seconds)}


def uploads():
    return [Upload(u.filename, u.stream) for u in request.files.getlist('files')]


@app.route('/job/<job_id>')
def show_job(job_id):
    job = jobs.find(job_id)
    if job is None:
        abort(404)
    size = 0
    if job['state'] == 'done':
        if not os.path.exists(job['result']):
            abort(404)
        size = os.path.getsize(job['result'])
    return render_template('job.html', job=job, tool=TOOLS[job['tool']], size=size,
                           filename=os.path.basename(job['result']))


@app.route('/job/<job_id>/state')
def job_state(job_id):
    job = jobs.find(job_id)
    if job is None:
        return jsonify(state='gone'), 404
    return jsonify(state=job['state'], progress=job['progress'])


@app.route('/job/<job_id>/cancel', methods=['POST'])
def cancel_job(job_id):
    jobs.cancel(job_id)
    return redirect(url_for('show_job', job_id=job_id), 303)


@app.route('/job/<job_id>/file')
def job_file(job_id):
    job = jobs.find(job_id)
    if job is None or job['state'] != 'done' or not os.path.exists(job['result']):
        abort(404)
    return send_file(job['result'], as_attachment=True, max_age=0)


@app.errorhandler(RedisDown)
def redis_down(e):
    app.logger.error('cant reach redis: %s', e)
    return render_template('switched_off.html'), 503


@app.errorhandler(404)
def not_found(e):
    return render_template('not_found.html'), 404


@app.route('/too-big')
@app.errorhandler(413)
def too_big(e=None):
    return render_template('too_big.html', limit=settings.MAX_MB), 413


@app.route('/')
def index():
    return render_template('index.html', groups=GROUPS)


@app.route('/hidden-data/look', methods=['POST'])
def look_for_hidden_data():
    with tempfile.TemporaryDirectory(prefix=PREFIX, dir=settings.FOLDER) as folder:
        files = {}
        try:
            files = save_uploads(uploads(), folder, TOOLS['hidden_data'])
            return jsonify(found=tools.find_hidden_data(list(files)[0]))
        except ValueError as e:
            return jsonify(error=user_message(e, files)), 400


def tool_page():
    tool = TOOLS[request.endpoint]
    template = f'{tool.name}.html'
    if request.method == 'GET':
        return render_template(template)
    try:
        if tool.name == 'password' and request.form.get('repeat') != request.form.get('password'):
            raise ValueError('the two passwords are not the same')
        if tool.name in QUICK_TOOLS:
            output = run_quick_tool(tool, uploads(), request.form)
            return send_file(output, as_attachment=True)
        job_id = start_slow_tool(tool, uploads(), request.form)
        return redirect(url_for('show_job', job_id=job_id), 303)
    except ValueError as e:
        return render_template(template, error=e), 400


for name in TOOLS:
    app.add_url_rule('/' + name.replace('_', '-'), name, tool_page, methods=['GET', 'POST'])
app.jinja_env.globals['ocr_languages'] = tools.ocr_languages


if __name__ == '__main__':
    app.run()
