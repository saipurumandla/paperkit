const list = document.getElementById('thumbs');
const preview = document.getElementById('preview');
const paper = preview.querySelector('.paper');
const canvas = preview.querySelector('canvas');
const back = document.getElementById('back');
const forward = document.getElementById('forward');
const MM = 25.4 / 72;
let pdf = null;
let drawing = null;
let changed = null;

// page that is open now, its size is in mm
export const view = {number: 1, width: 0, height: 0, paper};

async function showPage(wanted) {
  view.number = wanted;
  const page = await pdf.getPage(wanted);
  if (view.number !== wanted) {
    return;
  }
  if (drawing) {
    drawing.cancel();
  }
  const plain = page.getViewport(1);
  view.width = plain.width * MM;
  view.height = plain.height * MM;
  preview.hidden = false;
  const viewport = page.getViewport(
    paper.clientWidth * (window.devicePixelRatio || 1) / plain.width);
  canvas.width = viewport.width;
  canvas.height = viewport.height;
  document.getElementById('which').textContent = `Page ${view.number} of ${pdf.numPages}`;
  back.disabled = view.number === 1;
  forward.disabled = view.number === pdf.numPages;
  changed();
  drawing = page.render({canvasContext: canvas.getContext('2d'), viewport: viewport});
  drawing.promise.catch(() => {});
}

// mm from the top left corner of the page
export function place(event) {
  const area = canvas.getBoundingClientRect();
  const inside = (x, most) => Math.max(0, Math.min(x, most));
  return {
    x: inside((event.clientX - area.left) / area.width * view.width, view.width),
    y: inside((event.clientY - area.top) / area.height * view.height, view.height)
  };
}

export function follow(event, move, done = () => {}) {
  const onMove = event => move(place(event));
  function stop() {
    paper.removeEventListener('pointermove', onMove);
    paper.removeEventListener('pointerup', stop);
    paper.removeEventListener('pointercancel', stop);
    done();
  }
  event.preventDefault();
  paper.setPointerCapture(event.pointerId);
  paper.addEventListener('pointermove', onMove);
  paper.addEventListener('pointerup', stop);
  paper.addEventListener('pointercancel', stop);
}

export async function openPage(wanted) {
  if (wanted !== view.number) {
    await showPage(wanted);
  }
}

// calls first for a new file, then onPage for every page that is opened
export function showPages(onPage, first = () => {}) {
  changed = onPage;
  list.addEventListener('pages', event => {
    pdf = event.detail;
    first();
    showPage(1).catch(() => {
      preview.hidden = true;
    });
  });
  document.getElementById('files').addEventListener('change', () => {
    preview.hidden = true;
  });
  back.addEventListener('click', () => showPage(view.number - 1));
  forward.addEventListener('click', () => showPage(view.number + 1));
}
