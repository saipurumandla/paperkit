import {countText} from './names.js';
import {openPage, showPages, view} from './viewer.js';

const list = document.getElementById('thumbs');
const layer = document.getElementById('marks');
const box = document.getElementById('fields');
const state = document.getElementById('state');
const button = document.querySelector('.main');
// name of the field -> its input, first value and places
let fields = new Map();
let current = 0;

function readValue({input, kind}) {
  return kind === 'check' ? input.checked
    : kind === 'radio' ? (input.querySelector(':checked') || {value: ''}).value : input.value;
}

function isChanged(field) {
  return readValue(field) !== field.first;
}

function save() {
  const values = {};
  fields.forEach((field, name) => {
    if (isChanged(field)) {
      values[name] = readValue(field);
    }
  });
  const number = Object.keys(values).length;
  document.getElementById('values').value = number ? JSON.stringify(values) : '';
  button.disabled = !number;
}

function showMark(field, place) {
  const {mark} = place;
  const value = readValue(field);
  const changed = isChanged(field);
  mark.className = changed ? 'changed' : '';
  mark.classList.toggle('open', field.item.contains(document.activeElement));
  mark.textContent = !changed ? '' : field.kind === 'check' ? (value ? 'x' : '')
    : field.kind === 'radio' ? (value === place.choice ? 'x' : '') : value;
}

function showMarks() {
  layer.textContent = '';
  fields.forEach(field => field.places.filter(place => place.page === view.number).forEach(place => {
    const mark = document.createElement('div');
    const [x, y, width, height] = place.area;
    mark.style.left = 100 * x + '%';
    mark.style.top = 100 * y + '%';
    mark.style.width = 100 * width + '%';
    mark.style.height = 100 * height + '%';
    mark.style.fontSize = Math.min(height * layer.parentNode.clientHeight * 0.7,
      0.02 * layer.parentNode.clientWidth) + 'px';
    mark.addEventListener('click', () => {
      (field.item.querySelector(`input[value="${CSS.escape(place.choice || '')}"]`) ||
        field.item.querySelector('input, select, textarea')).focus();
    });
    place.mark = mark;
    showMark(field, place);
    layer.append(mark);
  }));
}

function makeSelect(note) {
  const select = document.createElement('select');
  const known = note.options.some(option => option.exportValue === note.value);
  if (!known) {
    select.append(new Option(note.value, note.value));
  }
  note.options.forEach(option => select.append(new Option(option.displayValue, option.exportValue)));
  select.value = note.value;
  return select;
}

function makeText(note) {
  const input = document.createElement(note.multiLine ? 'textarea' : 'input');
  if (note.multiLine) {
    input.rows = 4;
  }
  if (note.maxLen) {
    input.maxLength = note.maxLen;
  }
  input.autocomplete = 'off';
  input.value = note.value;
  return input;
}

function makeCheck(note, type) {
  const label = document.createElement('label');
  const input = document.createElement('input');
  label.className = 'choice';
  input.type = type;
  input.name = 'field ' + note.fieldName;
  // without this the browser sends it too
  input.setAttribute('form', 'nothing');
  label.append(input);
  return [label, input];
}

function addField(note, title) {
  const item = document.createElement('div');
  const field = {item, places: []};
  item.className = 'field';
  if (note.checkBox) {
    const [label, input] = makeCheck(note, 'checkbox');
    input.checked = note.value !== '' && note.value !== 'Off';
    label.append(title);
    item.append(label);
    Object.assign(field, {kind: 'check', input});
  } else if (note.radioButton) {
    const group = document.createElement('fieldset');
    const legend = document.createElement('legend');
    legend.textContent = title;
    group.append(legend);
    item.append(group);
    Object.assign(field, {kind: 'radio', input: group});
  } else {
    const label = document.createElement('label');
    const input = note.options ? makeSelect(note) : makeText(note);
    input.id = 'field-' + fields.size;
    label.htmlFor = input.id;
    label.textContent = title;
    item.append(label, input);
    Object.assign(field, {kind: 'text', input});
  }
  fields.set(note.fieldName, field);
  box.append(item);
  item.addEventListener('focusin', async () => {
    if (!field.places.some(place => place.page === view.number)) {
      await openPage(field.places[0].page);
    }
    showMarks();
  });
  item.addEventListener('input', () => {
    field.places.filter(place => place.mark).forEach(place => showMark(field, place));
    save();
  });
  return field;
}

function addChoice(field, note) {
  const [label, input] = makeCheck(note, 'radio');
  input.value = note.buttonValue;
  input.checked = note.value === note.buttonValue;
  label.append(note.buttonValue);
  field.input.append(label);
}

function canFill(note) {
  return note.subtype === 'Widget' && !note.readOnly && !note.pushButton &&
    ['Tx', 'Ch', 'Btn'].includes(note.fieldType);
}

async function readFields(pdf) {
  const mine = ++current;
  fields = new Map();
  box.textContent = '';
  state.hidden = false;
  state.textContent = 'Looking for fields...';
  save();
  for (let number = 1; number <= pdf.numPages; number++) {
    const page = await pdf.getPage(number);
    const viewport = page.getViewport(1);
    const notes = await page.getAnnotations();
    if (mine !== current) {
      return;
    }
    notes.filter(canFill).forEach(note => {
      note.value = [].concat(note.fieldValue)[0] || '';
      const field = fields.get(note.fieldName) ||
        addField(note, note.alternativeText || note.fieldName.split('.').pop());
      if (note.radioButton) {
        addChoice(field, note);
      }
      const [x1, y1, x2, y2] = viewport.convertToViewportRectangle(note.rect);
      field.places.push({page: number, choice: note.buttonValue, area: [
        Math.min(x1, x2) / viewport.width, Math.min(y1, y2) / viewport.height,
        Math.abs(x2 - x1) / viewport.width, Math.abs(y2 - y1) / viewport.height]});
    });
  }
  fields.forEach(field => {
    field.first = readValue(field);
  });
  state.textContent = fields.size ? countText(fields.size, 'field')
    : 'There is no form in this file. Some forms only work in Adobe Reader.';
  showMarks();
  save();
}

list.addEventListener('pages', event => {
  readFields(event.detail).catch(() => {
    state.textContent = 'The fields of this file can not be read.';
  });
});
showPages(showMarks);
save();
