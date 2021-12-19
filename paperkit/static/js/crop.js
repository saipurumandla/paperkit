import {follow, place, showPages, view} from './viewer.js';

const SIDES = ['top', 'right', 'bottom', 'left'];
const SMALLEST = 4;
const box = view.paper.querySelector('.box');

function field(side) {
  return document.getElementById(side);
}

function readFields() {
  const cut = {};
  SIDES.forEach(side => {
    cut[side] = Math.max(0, Number(field(side).value.replace(',', '.')) || 0);
  });
  return cut;
}

function showBox() {
  const cut = readFields();
  box.style.top = 100 * cut.top / view.height + '%';
  box.style.bottom = 100 * cut.bottom / view.height + '%';
  box.style.left = 100 * cut.left / view.width + '%';
  box.style.right = 100 * cut.right / view.width + '%';
}

function writeFields(cut) {
  SIDES.forEach(side => {
    field(side).value = Math.round(cut[side] * 10) / 10;
  });
  showBox();
}

function drag(event) {
  const start = place(event);
  const old = readFields();
  const edges = event.target.getAttribute('data-edges');

  follow(event, now => {
    const cut = Object.assign({}, old);
    if (!edges) {
      cut.left = Math.min(start.x, now.x);
      cut.right = view.width - Math.max(start.x, now.x);
      cut.top = Math.min(start.y, now.y);
      cut.bottom = view.height - Math.max(start.y, now.y);
      if (view.width - cut.left - cut.right < SMALLEST ||
          view.height - cut.top - cut.bottom < SMALLEST) {
        return;
      }
    } else {
      if (edges.includes('left')) {
        cut.left = Math.min(now.x, view.width - old.right - SMALLEST);
      }
      if (edges.includes('right')) {
        cut.right = Math.min(view.width - now.x, view.width - old.left - SMALLEST);
      }
      if (edges.includes('top')) {
        cut.top = Math.min(now.y, view.height - old.bottom - SMALLEST);
      }
      if (edges.includes('bottom')) {
        cut.bottom = Math.min(view.height - now.y, view.height - old.top - SMALLEST);
      }
    }
    writeFields(cut);
  });
}

showPages(showBox);
view.paper.addEventListener('pointerdown', drag);
SIDES.forEach(side => field(side).addEventListener('input', () => view.width && showBox()));
