(function () {
  const input = document.querySelector('input[type=file]');
  const list = document.getElementById('thumbs');
  const WIDTH = 120;
  let current = 0;

  if (!input || !list || !window.pdfjsLib || !window.Promise) {
    return;
  }
  pdfjsLib.GlobalWorkerOptions.workerSrc = list.getAttribute('data-worker');

  function readFile(file) {
    return new Promise(function (resolve, reject) {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsArrayBuffer(file);
    });
  }

  function draw(page, canvas) {
    const dense = window.devicePixelRatio || 1;
    const viewport = page.getViewport(WIDTH / page.getViewport(1).width * dense);
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    return page.render({canvasContext: canvas.getContext('2d'), viewport: viewport}).promise;
  }

  function addPage(number) {
    const item = document.createElement('li');
    const canvas = document.createElement('canvas');
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', 'Page ' + number);
    item.appendChild(canvas);
    item.appendChild(document.createTextNode(number));
    list.appendChild(item);
    return canvas;
  }

  async function show() {
    const mine = ++current;
    list.textContent = '';
    if (input.files.length !== 1) {
      return;
    }
    // no eval, the file can come from a stranger
    const pdf = await pdfjsLib.getDocument({
      data: await readFile(input.files[0]),
      isEvalSupported: false
    }).promise;
    for (let number = 1; number <= pdf.numPages && mine === current; number++) {
      const page = await pdf.getPage(number);
      if (mine === current) {
        await draw(page, addPage(number));
      }
    }
    pdf.destroy();
  }

  function start() {
    // a broken file gets its message from the page count
    show().catch(() => {});
  }

  input.addEventListener('change', start);
  start();
})();
