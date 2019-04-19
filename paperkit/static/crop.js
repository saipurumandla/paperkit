(function () {
  const list = document.getElementById('thumbs');
  const preview = document.getElementById('preview');
  const SIDES = ['top', 'right', 'bottom', 'left'];
  const MM = 25.4 / 72;
  const SMALLEST = 4;
  let pdf = null;
  let number = 1;
  let size = null;
  let drawing = null;

  if (!list || !window.PointerEvent) {
    return;
  }
  const canvas = preview.querySelector('canvas');
  const paper = preview.querySelector('.paper');
  const box = preview.querySelector('.box');
  const back = document.getElementById('back');
  const forward = document.getElementById('forward');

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
    box.style.top = 100 * cut.top / size.height + '%';
    box.style.bottom = 100 * cut.bottom / size.height + '%';
    box.style.left = 100 * cut.left / size.width + '%';
    box.style.right = 100 * cut.right / size.width + '%';
  }

  function writeFields(cut) {
    SIDES.forEach(side => {
      field(side).value = Math.round(cut[side] * 10) / 10;
    });
    showBox();
  }

  async function showPage(wanted) {
    number = wanted;
    const page = await pdf.getPage(wanted);
    if (number !== wanted) {
      return;
    }
    if (drawing) {
      drawing.cancel();
    }
    const plain = page.getViewport(1);
    size = {width: plain.width * MM, height: plain.height * MM};
    preview.hidden = false;
    const viewport = page.getViewport(
      paper.clientWidth * (window.devicePixelRatio || 1) / plain.width);
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    document.getElementById('which').textContent = 'Page ' + number + ' of ' + pdf.numPages;
    back.disabled = number === 1;
    forward.disabled = number === pdf.numPages;
    showBox();
    drawing = page.render({canvasContext: canvas.getContext('2d'), viewport: viewport});
    drawing.promise.catch(() => {});
  }

  function place(event) {
    const area = canvas.getBoundingClientRect();
    const inside = (x, most) => Math.max(0, Math.min(x, most));
    return {
      x: inside((event.clientX - area.left) / area.width * size.width, size.width),
      y: inside((event.clientY - area.top) / area.height * size.height, size.height)
    };
  }

  function drag(event) {
    const start = place(event);
    const old = readFields();
    const edges = event.target.getAttribute('data-edges');

    function move(event) {
      const now = place(event);
      const cut = Object.assign({}, old);
      if (!edges) {
        cut.left = Math.min(start.x, now.x);
        cut.right = size.width - Math.max(start.x, now.x);
        cut.top = Math.min(start.y, now.y);
        cut.bottom = size.height - Math.max(start.y, now.y);
        if (size.width - cut.left - cut.right < SMALLEST ||
            size.height - cut.top - cut.bottom < SMALLEST) {
          return;
        }
      } else {
        if (edges.includes('left')) {
          cut.left = Math.min(now.x, size.width - old.right - SMALLEST);
        }
        if (edges.includes('right')) {
          cut.right = Math.min(size.width - now.x, size.width - old.left - SMALLEST);
        }
        if (edges.includes('top')) {
          cut.top = Math.min(now.y, size.height - old.bottom - SMALLEST);
        }
        if (edges.includes('bottom')) {
          cut.bottom = Math.min(size.height - now.y, size.height - old.top - SMALLEST);
        }
      }
      writeFields(cut);
    }

    function stop() {
      paper.removeEventListener('pointermove', move);
      paper.removeEventListener('pointerup', stop);
      paper.removeEventListener('pointercancel', stop);
    }

    event.preventDefault();
    paper.setPointerCapture(event.pointerId);
    paper.addEventListener('pointermove', move);
    paper.addEventListener('pointerup', stop);
    paper.addEventListener('pointercancel', stop);
  }

  list.addEventListener('pages', event => {
    pdf = event.detail;
    showPage(1).catch(() => {
      preview.hidden = true;
    });
  });
  document.getElementById('files').addEventListener('change', () => {
    preview.hidden = true;
  });
  back.addEventListener('click', () => showPage(number - 1));
  forward.addEventListener('click', () => showPage(number + 1));
  paper.addEventListener('pointerdown', drag);
  SIDES.forEach(side => field(side).addEventListener('input', () => pdf && showBox()));
})();
