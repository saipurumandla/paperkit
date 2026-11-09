import {byName, countText, errorText} from './names.js';
import {WIDTH, available, drawPage, openPdf} from './pdf.js';

const input = document.getElementById('files');
const form = input.form;
const list = document.getElementById('thumbs');
const chosen = document.getElementById('chosen');
const button = form.querySelector('.main');
const buttonText = button.textContent;
let current = 0;
let pdf = null;
let counts = true;

// pages that are on the screen and have no picture yet
const waiting = new Set();
const AT_ONCE = 12;
let drawing = 0;

const observer = new IntersectionObserver(noticeVisible, {rootMargin: '300px'});

async function drawNumber(canvas) {
  await drawPage(await pdf.getPage(Number(canvas.closest('li').getAttribute('data-page'))), canvas);
}

async function drawWaiting() {
  if (!waiting.size || drawing >= AT_ONCE) {
    return;
  }
  const middle = window.innerHeight / 2;
  const away = canvas => Math.abs(canvas.getBoundingClientRect().top - middle);
  const canvas = [...waiting].reduce((near, other) => away(other) < away(near) ? other : near);
  waiting.delete(canvas);
  observer.unobserve(canvas);
  drawing++;
  await drawNumber(canvas).catch(() => {});
  drawing--;
  drawWaiting();
}

function noticeVisible(entries) {
  // a page that is away again after a fast scroll is not drawn
  entries.forEach(({isIntersecting, target}) => {
    waiting.delete(target);
    if (isIntersecting) {
      waiting.add(target);
    }
  });
  for (let free = drawing; free < AT_ONCE; free++) {
    drawWaiting();
  }
}

function addSheet(picture, label) {
  const item = document.createElement('li');
  const page = document.createElement('div');
  const text = document.createElement('span');
  page.className = 'page';
  page.appendChild(picture);
  text.textContent = label;
  item.appendChild(page);
  item.appendChild(text);
  list.appendChild(item);
  return item;
}

function newCanvas(ratio) {
  const canvas = document.createElement('canvas');
  canvas.width = WIDTH;
  // a guess until it is drawn, so the list does not jump much
  canvas.height = WIDTH * ratio;
  return canvas;
}

async function showPages(file, mine) {
  const opened = await openPdf(file, counts);
  if (mine !== current) {
    opened.destroy();
    return;
  }
  pdf = opened;
  chosen.textContent = file.name + ', ' + countText(pdf.numPages, 'page');
  const first = (await pdf.getPage(1)).getViewport(1);
  for (let number = 1; number <= opened.numPages && mine === current; number++) {
    const canvas = newCanvas(first.height / first.width);
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', 'Page ' + number);
    addSheet(canvas, number).setAttribute('data-page', number);
    observer.observe(canvas);
  }
  list.dispatchEvent(new CustomEvent('pages', {detail: opened}));
}

function blankSheet(file) {
  const sheet = document.createElement('div');
  sheet.className = 'blank';
  sheet.textContent = file.name.includes('.') ? file.name.split('.').pop().slice(0, 5) : '';
  return sheet;
}

function showPicture(file) {
  const image = document.createElement('img');
  image.alt = '';
  image.onload = image.onerror = () => URL.revokeObjectURL(image.src);
  image.src = URL.createObjectURL(file);
  addSheet(image, file.name);
}

async function showFirstPage(file, mine) {
  const sheet = blankSheet(file);
  const item = addSheet(sheet, file.name);
  const note = document.createElement('small');
  item.appendChild(note);
  if (!available) {
    return;
  }
  try {
    const opened = await openPdf(file, counts);
    if (mine === current) {
      const canvas = newCanvas(1.414);
      note.textContent = countText(opened.numPages, 'page');
      await drawPage(await opened.getPage(1), canvas);
      sheet.parentNode.replaceChild(canvas, sheet);
    }
    opened.destroy();
  } catch (error) {
    if (counts) {
      note.textContent = errorText(file, error).slice(file.name.length);
      note.className = 'bad';
    }
  }
}

async function show() {
  const mine = ++current;
  const files = [].slice.call(input.files).sort(byName);
  counts = input.hasAttribute('data-count');
  observer.disconnect();
  waiting.clear();
  list.textContent = '';
  chosen.textContent = '';
  chosen.className = '';
  button.textContent = files.length > 1 && button.hasAttribute('data-many')
    ? button.getAttribute('data-many').replace('{n}', files.length) : buttonText;
  form.classList.toggle('filled', files.length > 0);
  if (pdf) {
    pdf.destroy();
    pdf = null;
  }
  if (!files.length) {
    return;
  }
  if (counts && files.length === 1 && (!input.multiple || input.hasAttribute('data-batch'))) {
    chosen.textContent = files[0].name;
    try {
      await showPages(files[0], mine);
    } catch (error) {
      if (mine === current) {
        chosen.textContent = errorText(files[0], error);
        chosen.className = 'bad';
      }
    }
    return;
  }
  chosen.textContent = input.multiple ? countText(files.length, 'file') + ', sorted by name' : '';
  for (const file of files) {
    if (mine !== current) {
      return;
    }
    if (file.type.startsWith('image/')) {
      showPicture(file);
    } else {
      await showFirstPage(file, mine);
    }
  }
}

input.addEventListener('change', show);
show();
