import {countText, errorText} from './names.js';
import {available, drawPage, openPdf} from './pdf.js';

const button = document.querySelector('.main');
const inputs = [...document.querySelectorAll('.files input')];

async function show(input) {
  const box = input.parentNode;
  const file = input.files[0];
  const note = box.querySelector('span');
  const old = box.querySelector('canvas');
  if (old) {
    old.remove();
  }
  box.classList.toggle('has-file', Boolean(file));
  button.disabled = inputs.some(other => !other.files.length);
  note.className = '';
  note.textContent = file ? file.name : 'choose or drop it here';
  if (!file || !available) {
    return;
  }
  try {
    const pdf = await openPdf(file, true);
    const canvas = document.createElement('canvas');
    await drawPage(await pdf.getPage(1), canvas);
    if (file === input.files[0]) {
      note.textContent = `${file.name}, ${countText(pdf.numPages, 'page')}`;
      box.prepend(canvas);
    }
    pdf.destroy();
  } catch (error) {
    if (file === input.files[0]) {
      note.textContent = errorText(file, error);
      note.className = 'bad';
    }
  }
}

inputs.forEach(input => {
  input.addEventListener('change', () => show(input));
  show(input);
});
