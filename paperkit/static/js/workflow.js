import {drawFields, readFields} from './fields.js';
import {countText} from './names.js';
import {checkWorkflow} from './saved.js';
import {forgetLink, startSharing} from './share.js';
import {startSuggest} from './suggest.js';

const ACCEPT = {
  pdf: ['.pdf', 'Choose pdf files'],
  image: ['.jpg,.jpeg,.png', 'Choose jpg or png images'],
  office: ['.doc,.docx,.odt,.xls,.xlsx,.ods,.ppt,.pptx,.odp', 'Choose documents']
};
const groups = JSON.parse(document.getElementById('tools').textContent);
const tools = new Map(groups.flatMap(group => group[1]).map(tool => [tool.name, tool]));
const list = document.getElementById('steps');
const field = document.getElementById('workflow');
const files = document.getElementById('files');
const news = document.getElementById('news');
const button = files.form.querySelector('.main');
const usual = news.textContent;
let count = 0;

function toolOf(item) {
  return tools.get(item.dataset.tool);
}

function problem(items) {
  const chain = items.map(toolOf);
  for (let i = 1; i < chain.length; i++) {
    if (chain[i - 1].gives !== 'pdf') {
      return `${chain[i - 1].title} makes no pdf, so it can only be the last step.`;
    }
    if (chain[i].kind !== 'pdf' || chain[i].least > 1) {
      return `${chain[i].title} can only be the first step.`;
    }
  }
  return '';
}

function askForFiles(tool) {
  const [accept, label] = ACCEPT[tool ? tool.kind || 'pdf' : 'pdf'];
  files.closest('.chosen').hidden = Boolean(tool && !tool.kind);
  if (files.accept === accept) {
    return;
  }
  files.accept = accept;
  files.toggleAttribute('data-count', accept === '.pdf');
  files.labels[0].querySelector('strong').textContent = label;
  files.dispatchEvent(new Event('change'));
}

function update() {
  const items = Array.from(list.children);
  const steps = items.map((item, i) => {
    const options = readFields(item, toolOf(item));
    item.querySelector('strong').textContent = `${i + 1}. ${toolOf(item).title}`;
    item.querySelector('summary span').textContent = Object.values(options).join(', ');
    item.querySelector('[data-move="-1"]').disabled = i === 0;
    item.querySelector('[data-move="1"]').disabled = i === items.length - 1;
    return {tool: item.dataset.tool.replace(/_/g, '-'), options};
  });
  const wrong = problem(items);
  field.value = steps.length ? JSON.stringify({steps}) : '';
  document.getElementById('keep').hidden = !steps.length;
  forgetLink();
  document.getElementById('start').hidden = steps.length > 0;
  news.textContent = wrong || (steps.length ? usual : 'Add a step first.');
  news.classList.toggle('bad', Boolean(wrong));
  button.disabled = Boolean(wrong) || !steps.length;
  const many = files.files.length > 1 ? ` on ${files.files.length} files` : '';
  button.textContent = steps.length ? `Run ${countText(steps.length, 'step')}${many}` : 'Run';
  askForFiles(items.length ? toolOf(items[0]) : null);
}

function addStep(name, options = {}, open = true) {
  const item = document.getElementById('step').content.firstElementChild.cloneNode(true);
  item.dataset.tool = name;
  drawFields(item.querySelector('.fields'), `step-${++count}`, tools.get(name), options);
  const details = item.querySelector('details');
  details.open = open && Object.keys(tools.get(name).fields).length > 0;
  details.classList.toggle('plain-step', !Object.keys(tools.get(name).fields).length);
  list.append(item);
  return item;
}

function load({steps}, open = false) {
  list.textContent = '';
  steps.forEach(step => addStep(step.tool.replace(/-/g, '_'), step.options || {}, open));
}

document.getElementById('add').addEventListener('click', () => {
  list.querySelectorAll('details').forEach(details => {
    details.open = false;
  });
  const item = addStep(document.getElementById('next').value);
  update();
  (item.querySelector('input, select') || item.querySelector('summary')).focus();
});

list.addEventListener('click', event => {
  const move = event.target.closest('[data-move]');
  if (!move) {
    return;
  }
  const item = move.closest('li');
  if (move.dataset.move === '-1') {
    item.previousElementSibling.before(item);
  } else if (move.dataset.move === '1') {
    item.nextElementSibling.after(item);
  } else {
    const near = item.nextElementSibling || item.previousElementSibling;
    item.remove();
    (near ? near.querySelector('summary') : document.getElementById('next')).focus();
  }
  update();
  if (item.isConnected) {
    move.disabled ? item.querySelector('[data-move]:not(:disabled)').focus() : move.focus();
  }
});

list.addEventListener('input', update);
files.addEventListener('change', update);
files.form.addEventListener('invalid', event => {
  // a closed step hides the field that is wrong
  const details = event.target.closest('details');
  if (details) {
    details.open = true;
  }
}, true);

files.form.addEventListener('submit', () => sessionStorage.setItem('workflow', field.value));
try {
  load(JSON.parse(field.value || sessionStorage.getItem('workflow') || '{"steps": []}'));
} catch (error) {
  console.warn('cant read this workflow', error);
}
update();
startSharing(tools, () => JSON.parse(field.value).steps, workflow => {
  load(workflow);
  update();
});
startSuggest(workflow => {
  load(checkWorkflow(workflow, tools), true);
  update();
});
