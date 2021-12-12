import {Problem, byName} from './names.js';

const input = document.getElementById('files');
const form = input.form;
const button = form.querySelector('.main');

function download(file) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(file);
  link.download = file.name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}

function showError(text) {
  const old = form.querySelector('.error');
  if (old) {
    old.remove();
  }
  if (text) {
    const box = document.createElement('p');
    box.className = 'error';
    box.setAttribute('role', 'alert');
    box.textContent = text;
    form.querySelector('.side').prepend(box);
  }
}

async function run(make) {
  const text = button.textContent;
  showError('');
  button.disabled = true;
  button.textContent = 'Working...';
  // so the button is drawn before the hard work starts
  await new Promise(resolve => setTimeout(resolve, 50));
  try {
    download(await make(Array.from(input.files).sort(byName)));
  } catch (error) {
    showError(error instanceof Problem ? error.message
      : 'This did not work in your browser, try it on the server.');
  }
  button.textContent = text;
  button.disabled = false;
}

export function runHere(make) {
  form.addEventListener('submit', function (event) {
    event.preventDefault();
    run(make);
  });
  document.getElementById('here').hidden = false;
  document.getElementById('sent').hidden = true;
  const server = document.getElementById('server');
  server.hidden = false;
  server.querySelector('button').addEventListener('click', () => form.submit());
}

export function onlyFile(files) {
  if (!files.length) {
    throw new Problem('choose a file first');
  }
  return files[0];
}
