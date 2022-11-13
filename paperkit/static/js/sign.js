import {follow, place, showPages, view} from './viewer.js';

const pad = document.getElementById('pad');
const pen = pad.getContext('2d');
const mark = document.getElementById('mark');
const picture = document.getElementById('picture');
const key = document.getElementById('key');
const own = document.getElementById('own');
const state = document.getElementById('state');
const button = document.querySelector('.main');
const buttonText = button.textContent;
const SMALLEST = 5;
const FIRST_WIDTH = 60;
const BIGGEST = 900;
// page, x, y and width in mm, shape is height / width
let box = null;
let shape = 1;
let empty = true;

function save() {
  const ready = box && picture.files.length;
  document.getElementById('place').value = ready
    ? [box.page, box.x, box.y, box.width, box.width * shape]
      .map((value, i) => i ? value.toFixed(2) : value).join(',') : '';
  document.getElementById('with-key').hidden = !key.files.length;
  document.getElementById('no-key').hidden = key.files.length > 0;
  button.textContent = ready ? `Sign on page ${box.page}` : buttonText;
  button.disabled = !ready && !key.files.length;
}

function show() {
  mark.hidden = !box || !picture.files.length || box.page !== view.number;
  if (!mark.hidden) {
    mark.style.left = 100 * box.x / view.width + '%';
    mark.style.top = 100 * box.y / view.height + '%';
    mark.style.width = 100 * box.width / view.width + '%';
    mark.style.height = 100 * box.width * shape / view.height + '%';
  }
  save();
}

function change(x, y, width) {
  box.page = view.number;
  box.width = Math.max(SMALLEST, Math.min(width, view.width, view.height / shape));
  box.x = Math.max(0, Math.min(x, view.width - box.width));
  box.y = Math.max(0, Math.min(y, view.height - box.width * shape));
  show();
}

function putOnPage() {
  if (!view.width || !picture.files.length) {
    save();
  } else if (box) {
    change(box.x, box.y, box.width);
  } else {
    box = {};
    change(view.width * 0.55, view.height * 0.75, FIRST_WIDTH);
  }
}

// cuts the empty part around the lines away
function inkArea(canvas) {
  const {width, height} = canvas;
  const {data} = canvas.getContext('2d').getImageData(0, 0, width, height);
  let [left, top, right, bottom] = [width, height, 0, 0];
  for (let i = 3; i < data.length; i += 4) {
    if (data[i] > 20) {
      const x = (i - 3) / 4 % width;
      const y = Math.floor((i - 3) / 4 / width);
      left = Math.min(left, x);
      right = Math.max(right, x + 1);
      top = Math.min(top, y);
      bottom = Math.max(bottom, y + 1);
    }
  }
  return {left, top, width: right - left, height: bottom - top};
}

function usePicture(canvas) {
  const area = inkArea(canvas);
  if (area.width < 5 || area.height < 2) {
    state.textContent = 'There is nothing to see in this picture.';
    return;
  }
  const cut = document.createElement('canvas');
  cut.width = area.width;
  cut.height = area.height;
  cut.getContext('2d').drawImage(canvas, -area.left, -area.top);
  // toBlob can be late, then the old picture would be sent
  const url = cut.toDataURL();
  const bytes = Uint8Array.from(atob(url.split(',')[1]), letter => letter.charCodeAt(0));
  const files = new DataTransfer();
  files.items.add(new File([bytes], 'signature.png', {type: 'image/png'}));
  picture.files = files.files;
  shape = area.height / area.width;
  mark.querySelector('img').src = url;
  putOnPage();
}

function clear() {
  pen.clearRect(0, 0, pad.width, pad.height);
  empty = true;
  picture.value = '';
  own.value = '';
  state.textContent = 'Draw with a finger, a pen or the mouse.';
  show();
}

function padPlace(event) {
  const area = pad.getBoundingClientRect();
  return [(event.clientX - area.left) / area.width * pad.width,
    (event.clientY - area.top) / area.height * pad.height];
}

pad.addEventListener('pointerdown', event => {
  event.preventDefault();
  pad.setPointerCapture(event.pointerId);
  if (own.value) {
    clear();
  }
  pen.lineWidth = 5;
  pen.lineCap = pen.lineJoin = 'round';
  pen.strokeStyle = '#12224f';
  let last = padPlace(event);
  function move(event) {
    const now = padPlace(event);
    pen.beginPath();
    pen.moveTo(...last);
    pen.lineTo(...now);
    pen.stroke();
    last = now;
    empty = false;
  }
  function stop() {
    pad.removeEventListener('pointermove', move);
    pad.removeEventListener('pointerup', stop);
    pad.removeEventListener('pointercancel', stop);
    if (!empty) {
      usePicture(pad);
    }
  }
  pad.addEventListener('pointermove', move);
  pad.addEventListener('pointerup', stop);
  pad.addEventListener('pointercancel', stop);
});

// white paper becomes transparent, dark lines stay
function removePaper(canvas) {
  const context = canvas.getContext('2d');
  const image = context.getImageData(0, 0, canvas.width, canvas.height);
  const {data} = image;
  for (let i = 0; i < data.length; i += 4) {
    const light = 0.3 * data[i] + 0.59 * data[i + 1] + 0.11 * data[i + 2];
    data[i + 3] = Math.min(data[i + 3], Math.max(0, Math.min(255, (170 - light) * 4)));
  }
  context.putImageData(image, 0, 0);
}

function readPhoto(file) {
  const image = new Image();
  image.onload = () => {
    const scale = Math.min(1, BIGGEST / Math.max(image.width, image.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(image.width * scale));
    canvas.height = Math.max(1, Math.round(image.height * scale));
    canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
    URL.revokeObjectURL(image.src);
    removePaper(canvas);
    pen.clearRect(0, 0, pad.width, pad.height);
    const fit = Math.min(pad.width / canvas.width, pad.height / canvas.height);
    pen.drawImage(canvas, 0, 0, canvas.width * fit, canvas.height * fit);
    state.textContent = 'White paper is left out, only the dark lines are used.';
    usePicture(canvas);
  };
  image.onerror = () => {
    state.textContent = 'This picture can not be opened, use a jpg or png.';
  };
  image.src = URL.createObjectURL(file);
}

view.paper.addEventListener('pointerdown', event => {
  if (!picture.files.length) {
    return;
  }
  const start = place(event);
  const old = box;
  if (event.target.tagName === 'I') {
    const {x, y, width} = old;
    follow(event, now => change(x, y, width + now.x - start.x));
    return;
  }
  if (!mark.contains(event.target)) {
    change(start.x - old.width / 2, start.y - old.width * shape / 2, old.width);
  }
  const {x, y} = box;
  mark.focus();
  follow(event, now => change(x + now.x - start.x, y + now.y - start.y, box.width));
});

mark.addEventListener('keydown', event => {
  const step = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
  if (step) {
    event.preventDefault();
    if (event.shiftKey) {
      change(box.x, box.y, box.width + step[0] + step[1]);
    } else {
      change(box.x + step[0], box.y + step[1], box.width);
    }
  }
});

own.addEventListener('change', () => own.files.length && readPhoto(own.files[0]));
document.getElementById('clear').addEventListener('click', clear);
key.addEventListener('change', save);
showPages(show, putOnPage);
picture.value = '';
save();
