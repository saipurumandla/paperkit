import {countText} from './names.js';
import {cover, isCovered, suggest, uncover} from './redact.js';
import {openPage, view} from './viewer.js';

const KINDS = {
  names: 'Names',
  addresses: 'Addresses',
  births: 'Births',
  numbers: 'Numbers',
  health: 'Health',
  money: 'Money',
  email: 'Email addresses',
  phone: 'Phone numbers',
  iban: 'Bank accounts',
  card: 'Cards'
};
const list = document.getElementById('suggested');
const reading = document.getElementById('reading');
const files = document.getElementById('files');
const button = document.getElementById('suggest');
let found = [];
let stop = new AbortController();

function pageButton(number) {
  const item = document.createElement('button');
  item.type = 'button';
  item.className = 'tab';
  item.textContent = number;
  item.setAttribute('aria-label', 'Show page ' + number);
  item.addEventListener('click', async () => {
    await openPage(number);
    // on a phone the page is far above the list
    view.paper.scrollIntoView({block: 'nearest'});
  });
  return item;
}

function writeItem(item) {
  const line = document.createElement('li');
  const label = document.createElement('label');
  const pages = [...new Set(item.places.map(place => place[0]))];
  item.box = document.createElement('input');
  item.box.type = 'checkbox';
  item.box.addEventListener('change', () => {
    (item.box.checked ? cover : uncover)(item.places);
  });
  label.className = 'choice';
  label.append(item.box, ' ' + item.text);
  line.append(label, ...pages.slice(0, 5).map(pageButton));
  if (pages.length > 5) {
    line.append(` +${pages.length - 5}`);
  }
  return line;
}

function writeKind(kind, items) {
  const group = document.createElement('fieldset');
  const title = document.createElement('legend');
  const lines = document.createElement('ul');
  title.textContent = KINDS[kind];
  lines.append(...items.map(writeItem));
  group.append(title, lines);
  if (items.length > 1) {
    const all = document.createElement('button');
    all.type = 'button';
    all.className = 'plain';
    all.textContent = `Cover all ${items.length}`;
    all.addEventListener('click', () => cover(items.flatMap(item => item.places)));
    group.append(all);
  }
  return group;
}

function showList() {
  const groups = Object.keys(KINDS).map(kind => [kind, found.filter(item => item.kind === kind)]);
  list.replaceChildren(...groups.filter(([, items]) => items.length)
    .map(([kind, items]) => writeKind(kind, items)));
  suggest(found.flatMap(item => item.places));
  showChosen();
}

// the boxes decide, they can also come from the page
function showChosen() {
  found.forEach(item => {
    const covered = item.places.filter(isCovered).length;
    item.box.checked = covered === item.places.length;
    item.box.indeterminate = covered > 0 && !item.box.checked;
  });
}

document.getElementById('boxes').addEventListener('change', showChosen);

function read(part) {
  if (part.error) {
    reading.textContent = part.error;
    return;
  }
  found.push(...part.found);
  showList();
  if (part.done < part.total) {
    reading.textContent = `Reading part ${part.done + 1} of ${part.total}...`;
  } else {
    reading.textContent = (found.length ? `Found ${countText(found.length, 'text')}. ` : 'Nothing found. ') +
      (part.model === false ? 'There is no local model now, so names and addresses are not in this list.'
        : 'Nothing is covered before you pick it. It can miss some, so read every page too.');
  }
}

async function start() {
  const data = new FormData();
  data.append('files', files.files[0]);
  found = [];
  showList();
  reading.textContent = 'Looking...';
  const answer = await fetch('/redact/suggest', {method: 'POST', body: data, signal: stop.signal});
  const lines = answer.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = '';
  for (let part = await lines.read(); !part.done; part = await lines.read()) {
    const pieces = (rest + part.value).split('\n');
    rest = pieces.pop();
    pieces.forEach(piece => read(JSON.parse(piece)));
  }
  if (rest) {
    read(JSON.parse(rest));
  }
}

button.addEventListener('click', () => {
  button.disabled = true;
  start().catch(error => {
    if (error.name !== 'AbortError') {
      reading.textContent = 'No answer from the server, try again.';
    }
  }).finally(() => {
    button.disabled = false;
  });
});

files.addEventListener('change', () => {
  stop.abort();
  stop = new AbortController();
  found = [];
  list.textContent = '';
  reading.textContent = '';
});
