import {countText} from './names.js';
import {writePages} from './pagelist.js';
import {follow, place, showPages, view} from './viewer.js';

const layer = document.getElementById('boxes');
const field = document.getElementById('field');
const button = document.querySelector('.main');
const buttonText = button.textContent;
const kind = document.getElementById('kind');
const words = document.getElementById('words');
const SMALLEST = 1.5;
// each box has page, x, y, width and height in mm
let boxes = [];
let search = 0;

function save() {
  field.value = boxes.map(box => [box.page, box.x, box.y, box.width, box.height]
    .map((value, i) => i ? value.toFixed(2) : value).join(',')).join(';');
  const pages = new Set(boxes.map(box => box.page)).size;
  document.getElementById('count').textContent = boxes.length
    ? `${countText(boxes.length, 'place')} on ${countText(pages, 'page')}` : 'No box yet.';
  button.textContent = boxes.length ? `Redact ${countText(boxes.length, 'place')}` : buttonText;
  button.disabled = !boxes.length;
  layer.dispatchEvent(new Event('change'));
}

function showBox(box) {
  const style = box.item.style;
  style.left = 100 * box.x / view.width + '%';
  style.top = 100 * box.y / view.height + '%';
  style.width = 100 * box.width / view.width + '%';
  style.height = 100 * box.height / view.height + '%';
}

function change(box, x, y, width, height) {
  box.width = Math.max(SMALLEST, Math.min(width, view.width));
  box.height = Math.max(SMALLEST, Math.min(height, view.height));
  box.x = Math.max(0, Math.min(x, view.width - box.width));
  box.y = Math.max(0, Math.min(y, view.height - box.height));
  showBox(box);
  save();
}

function remove(box) {
  boxes = boxes.filter(other => other !== box);
  showBoxes();
  save();
}

function onKey(event, box) {
  const step = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
  if (event.key === 'Delete' || event.key === 'Backspace') {
    remove(box);
    document.getElementById('add').focus();
  } else if (step && event.shiftKey) {
    change(box, box.x, box.y, box.width + step[0], box.height + step[1]);
  } else if (step) {
    change(box, box.x + step[0], box.y + step[1], box.width, box.height);
  } else {
    return;
  }
  event.preventDefault();
}

function show(box) {
  const item = document.createElement('div');
  const close = document.createElement('button');
  item.tabIndex = 0;
  item.setAttribute('role', 'group');
  item.setAttribute('aria-label', 'Box on page ' + box.page);
  close.type = 'button';
  close.setAttribute('aria-label', 'Take this box away');
  close.innerHTML = '<svg class="icon"><use href="/static/feather/icons.svg#x"></use></svg>';
  close.addEventListener('click', () => remove(box));
  close.addEventListener('keydown', event => event.stopPropagation());
  item.addEventListener('keydown', event => onKey(event, box));
  item.append(close);
  layer.append(item);
  box.item = item;
  showBox(box);
}

function add(x, y, width, height) {
  const box = {page: view.number};
  boxes.push(box);
  show(Object.assign(box, {x, y, width, height}));
  return box;
}

function startBox(event) {
  const start = place(event);
  let box = null;
  follow(event, now => {
    const width = Math.abs(now.x - start.x);
    const height = Math.abs(now.y - start.y);
    if (!box && width > SMALLEST && height > SMALLEST) {
      box = add(start.x, start.y, width, height);
    }
    if (box) {
      change(box, Math.min(start.x, now.x), Math.min(start.y, now.y), width, height);
    }
  });
}

function moveBox(event, box) {
  const start = place(event);
  const {x, y} = box;
  box.item.focus();
  follow(event, now => change(box, x + now.x - start.x, y + now.y - start.y, box.width, box.height));
}

view.paper.addEventListener('pointerdown', event => {
  if (event.target.closest('button')) {
    return;
  }
  const box = boxes.find(other => other.item === event.target);
  if (box) {
    moveBox(event, box);
  } else {
    startBox(event);
  }
});

export function isCovered([page, x, y, width, height]) {
  return boxes.some(box => box.page === page && box.x <= x + 0.1 && box.y <= y + 0.1 &&
    box.x + box.width >= x + width - 0.1 && box.y + box.height >= y + height - 0.1);
}

async function find() {
  const answer = document.getElementById('answer');
  const data = new FormData();
  const mine = ++search;
  data.append('files', document.getElementById('files').files[0]);
  data.append('kind', kind.value);
  data.append('text', words.value);
  answer.textContent = 'Looking...';
  const result = await (await fetch('/redact/find', {method: 'POST', body: data})).json();
  if (mine !== search) {
    return;
  }
  if (result.error) {
    answer.textContent = result.error;
    return;
  }
  const found = result.found.filter(place => !isCovered(place));
  answer.textContent = !result.found.length ? 'Nothing found.'
    : !found.length ? 'All of them are covered already.'
      : `Covered ${countText(found.length, 'new place')} on page ` +
        writePages([...new Set(found.map(place => place[0]))]) + '.';
  cover(found);
}

function startSearch() {
  find().catch(() => {
    document.getElementById('answer').textContent = 'No answer from the server, try again.';
  });
}

kind.addEventListener('change', () => {
  words.hidden = kind.value !== 'text';
});
words.addEventListener('keydown', event => {
  if (event.key === 'Enter') {
    event.preventDefault();
    startSearch();
  }
});
document.getElementById('find').addEventListener('click', startSearch);

document.getElementById('add').addEventListener('click', () => {
  const box = add(0, 0, 0, 0);
  change(box, view.width / 2 - 20, view.height / 2 - 4, 40, 8);
  box.item.focus();
});

let suggested = [];

function outline(place) {
  const item = document.createElement('button');
  const [, x, y, width, height] = place;
  item.type = 'button';
  item.className = 'suggestion';
  item.setAttribute('aria-label', 'Cover this suggestion');
  item.addEventListener('click', () => cover([place]));
  layer.append(item);
  showBox({item, x, y, width, height});
}

// only shown on the pages, nothing is covered before somebody picks it
export function suggest(places) {
  suggested = places;
  showBoxes();
}

export function cover(places) {
  places.filter(place => !isCovered(place))
    .forEach(([page, x, y, width, height]) => boxes.push({page, x, y, width, height}));
  showBoxes();
  save();
}

export function uncover(places) {
  const same = (box, place) => place.every(
    (value, i) => Math.abs(value - [box.page, box.x, box.y, box.width, box.height][i]) < 0.1);
  boxes = boxes.filter(box => !places.some(place => same(box, place)));
  showBoxes();
  save();
}

function showBoxes() {
  layer.textContent = '';
  suggested.filter(place => place[0] === view.number && !isCovered(place)).forEach(outline);
  boxes.filter(box => box.page === view.number).forEach(show);
}

showPages(showBoxes, () => {
  boxes = [];
  suggested = [];
  search++;
  document.getElementById('answer').textContent = '';
  document.getElementById('places').hidden = false;
  save();
});
save();
