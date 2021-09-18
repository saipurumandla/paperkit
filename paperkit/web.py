import os

from flask import Flask, abort, jsonify, redirect, render_template, send_file, url_for
from redis.exceptions import ConnectionError as RedisDown

from paperkit import jobs, log, settings
from paperkit.catalog import TOOLS

log.setup()
app = Flask(__name__)


@app.context_processor
def for_templates():
    return {'keep_hours': settings.KEEP_HOURS}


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
    return render_template('problem.html', title='This did not work',
                           text='Slow tools are switched off now, try later.'), 503


@app.errorhandler(404)
def not_found(e):
    return render_template('problem.html', title='Nothing here',
                           text='Maybe the file is already deleted. You can make it again.'), 404


@app.route('/too-big')
def too_big():
    return render_template('problem.html', title='Files are too big',
                           text=f'All files together can have {settings.MAX_MB} MB.'), 413
