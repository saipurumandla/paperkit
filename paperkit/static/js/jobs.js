import {forget, load, remember} from './lastfiles.js';

const STATES = {
  queued: 'waiting',
  running: 'working',
  done: 'ready',
  failed: 'did not work',
  canceled: 'canceled'
};
const job = document.getElementById('job');
const last = document.getElementById('last');

async function askState(id) {
  try {
    return await (await fetch(`/job/${id}/state`)).json();
  } catch (e) {
    return null;
  }
}

function duration(start) {
  const passed = Math.round((Date.now() - start) / 1000);
  return passed < 60 ? `${passed} seconds` : `${Math.floor(passed / 60)} min ${passed % 60} s`;
}

function showProgress(answer, start) {
  const bar = job.querySelector('.bar');
  const text = document.getElementById('progress');
  const [done, total] = answer.progress.split('/').map(Number);
  if (total > 0) {
    const percent = 100 * done / total;
    bar.className = 'bar counted';
    bar.firstElementChild.style.width = percent + '%';
    bar.setAttribute('aria-valuenow', Math.round(percent));
    const unit = {step: 'Step', file: 'File', part: 'Part'}[job.dataset.unit];
    text.textContent = unit
      ? `${unit} ${Math.min(done + 1, total)} of ${total}` : `${done} of ${total} pages`;
  } else if (answer.state === 'running') {
    text.textContent = 'Working for ' + duration(start);
  }
}

function showSteps(steps) {
  const items = job.querySelectorAll('.results li');
  if (items.length !== steps.length) {
    location.reload();
    return;
  }
  steps.forEach((step, i) => {
    const [done, total] = step.progress.split('/');
    if (items[i].dataset.state !== step.state) {
      location.reload();
    } else if (step.state === 'running' && total) {
      items[i].querySelector('p').textContent = job.dataset.unit === 'file'
        ? `step ${Math.min(Number(done) + 1, total)} of ${total}` : `${done} of ${total}`;
    }
  });
}

async function watch() {
  const {id, text, state} = job.dataset;
  const start = Date.now();
  remember(id, text);
  while (job.querySelector('.bar')) {
    const answer = await askState(id);
    if (!answer) {
      document.getElementById('progress').textContent = 'No answer from the server, trying again';
    } else if (answer.state !== state) {
      location.reload();
      return;
    } else {
      showProgress(answer, start);
      showSteps(answer.steps);
    }
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
}

async function listJob({id, text}) {
  const list = last.querySelector('ul');
  const item = document.createElement('li');
  const link = document.createElement('a');
  const note = document.createElement('span');
  link.href = '/job/' + id;
  link.textContent = text;
  item.append(link, note);
  list.append(item);
  const answer = await askState(id);
  if (answer && answer.state === 'gone') {
    item.remove();
    forget(id);
  } else if (answer) {
    note.textContent = STATES[answer.state];
  }
  last.hidden = !list.children.length;
}

if (job) {
  watch();
}
if (last) {
  load().forEach(listJob);
}
