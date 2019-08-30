(function () {
  const input = document.querySelector('input[type=file]');
  const list = document.getElementById('thumbs');
  const WIDTH = 120;
  let current = 0;
  let pdf = null;

  if (!input || !list || !window.pdfjsLib || !window.IntersectionObserver) {
    return;
  }
  const observer = new IntersectionObserver(drawVisible, {rootMargin: '300px'});
  pdfjsLib.GlobalWorkerOptions.workerSrc = list.getAttribute('data-worker');

  function readFile(file) {
    return new Promise(function (resolve, reject) {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsArrayBuffer(file);
    });
  }

  async function draw(number, canvas) {
    const page = await pdf.getPage(number);
    const dense = window.devicePixelRatio || 1;
    const viewport = page.getViewport(WIDTH / page.getViewport(1).width * dense);
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    await page.render({canvasContext: canvas.getContext('2d'), viewport: viewport}).promise;
    page.cleanup();
  }

  function drawVisible(entries) {
    entries.filter(entry => entry.isIntersecting).forEach(entry => {
      observer.unobserve(entry.target);
      draw(Number(entry.target.closest('li').getAttribute('data-page')), entry.target).catch(() => {});
    });
  }

  function addPage(number, ratio) {
    const item = document.createElement('li');
    const page = document.createElement('div');
    const canvas = document.createElement('canvas');
    item.setAttribute('data-page', number);
    canvas.width = WIDTH;
    // a guess until it is drawn, so the list does not jump much
    canvas.height = WIDTH * ratio;
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', 'Page ' + number);
    page.className = 'page';
    page.appendChild(canvas);
    item.appendChild(page);
    item.appendChild(document.createTextNode(number));
    list.appendChild(item);
    return canvas;
  }

  async function show() {
    const mine = ++current;
    observer.disconnect();
    list.textContent = '';
    if (pdf) {
      pdf.destroy();
      pdf = null;
    }
    if (input.files.length !== 1) {
      return;
    }
    // no eval, the file can come from a stranger
    const opened = await pdfjsLib.getDocument({
      data: await readFile(input.files[0]),
      isEvalSupported: false
    }).promise;
    if (mine !== current) {
      opened.destroy();
      return;
    }
    pdf = opened;
    const first = (await pdf.getPage(1)).getViewport(1);
    for (let number = 1; number <= opened.numPages && mine === current; number++) {
      observer.observe(addPage(number, first.height / first.width));
    }
    list.dispatchEvent(new CustomEvent('pages', {detail: opened}));
  }

  function start() {
    // a broken file gets its message from the page count
    show().catch(() => {});
  }

  input.addEventListener('change', start);
  start();
})();
