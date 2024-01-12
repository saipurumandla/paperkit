import {checkWorkflow, linkTo, loadAll, saveAll} from './saved.js';

const box = document.getElementById('saved');
const list = box.querySelector('ul');
const name = document.getElementById('name');
const note = document.getElementById('saved-note');
const link = document.getElementById('link');
const sharing = document.getElementById('sharing');

function say(text, bad = false) {
  note.textContent = text;
  note.classList.toggle('bad', bad);
}

function newButton(text, action, label = text) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'plain';
  button.textContent = text;
  button.setAttribute('aria-label', label);
  button.addEventListener('click', action);
  return button;
}

// read gives the steps on the page, open puts others there
export function startSharing(tools, read, open) {
  function openChecked(data) {
    try {
      const workflow = checkWorkflow(data, tools);
      open(workflow);
      name.value = workflow.name;
      say(workflow.name ? `"${workflow.name}" is open.` : 'The workflow is open.');
    } catch (error) {
      say(error.message, true);
    }
  }

  function showSaved() {
    const all = loadAll();
    box.hidden = !all.length;
    list.textContent = '';
    all.forEach(workflow => {
      const item = document.createElement('li');
      const text = String(workflow.name);
      item.append(newButton(text, () => openChecked(workflow)), newButton('Delete', () => {
        saveAll(loadAll().filter(other => other.name !== workflow.name));
        showSaved();
        say(`"${text}" is deleted.`);
      }, `Delete ${text}`));
      list.append(item);
    });
  }

  function current() {
    return {name: name.value.trim(), steps: read()};
  }

  document.getElementById('save').addEventListener('click', () => {
    const workflow = current();
    if (!workflow.name) {
      say('Give it a name first.', true);
      name.focus();
      return;
    }
    try {
      saveAll([...loadAll().filter(other => other.name !== workflow.name), workflow]);
    } catch (error) {
      say('This browser does not let me save it. Save it as a file.', true);
      return;
    }
    showSaved();
    say(`"${workflow.name}" is saved in this browser.`);
  });

  document.getElementById('share').addEventListener('click', () => {
    sharing.hidden = false;
    link.value = linkTo(current());
    link.focus();
    link.select();
    // the browser allows it only with https or on the same computer
    if (navigator.clipboard) {
      navigator.clipboard.writeText(link.value).then(() => say('The link is copied.'), () => {});
    }
  });

  document.getElementById('save-file').addEventListener('click', () => {
    const workflow = current();
    const file = document.createElement('a');
    file.href = URL.createObjectURL(new Blob([JSON.stringify(workflow, null, 2)], {type: 'application/json'}));
    file.download = `${workflow.name.replace(/[^\w -]/g, '') || 'workflow'}.json`;
    file.click();
    setTimeout(() => URL.revokeObjectURL(file.href), 60000);
  });

  document.getElementById('open-file').addEventListener('change', async event => {
    const file = event.target.files[0];
    event.target.value = '';
    try {
      openChecked(JSON.parse(file.size < 100000 ? await file.text() : ''));
    } catch (error) {
      say(`${file.name} is not a workflow.`, true);
    }
  });

  function openLink() {
    if (!location.hash) {
      return;
    }
    try {
      openChecked(JSON.parse(decodeURIComponent(location.hash.slice(1))));
    } catch (error) {
      say('The link is broken, maybe a part of it is missing.', true);
    }
    history.replaceState(null, '', location.pathname);
  }

  window.addEventListener('hashchange', openLink);
  showSaved();
  openLink();
}

export function forgetLink() {
  sharing.hidden = true;
}
