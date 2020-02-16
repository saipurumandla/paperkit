(function () {
  const input = document.getElementById('files');
  const form = input.form;
  const list = document.getElementById('thumbs');
  const chosen = document.getElementById('chosen');
  const button = form.querySelector('.main');
  const buttonText = button.textContent;
  const counts = input.hasAttribute('data-count');
  const WIDTH = 160;
  let current = 0;
  let pdf = null;

  if (window.pdfjsLib) {
    pdfjsLib.GlobalWorkerOptions.workerSrc = list.getAttribute('data-worker');
  }
  const observer = new IntersectionObserver(drawVisible, {rootMargin: '300px'});

  // same order as by_name on the server
  function byName(a, b) {
    const left = a.name.toLowerCase().split(/(\d+)/);
    const right = b.name.toLowerCase().split(/(\d+)/);
    for (let i = 0; i < Math.min(left.length, right.length); i++) {
      const x = i % 2 ? Number(left[i]) : left[i];
      const y = i % 2 ? Number(right[i]) : right[i];
      if (x !== y) {
        return x < y ? -1 : 1;
      }
    }
    return left.length - right.length;
  }

  function readFile(file) {
    return new Promise(function (resolve, reject) {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsArrayBuffer(file);
    });
  }

  async function open(file) {
    // no eval, the file can come from a stranger
    const opened = await pdfjsLib.getDocument({
      data: await readFile(file),
      isEvalSupported: false
    }).promise;
    if (counts && await opened.getPermissions()) {
      opened.destroy();
      throw {name: 'PasswordException'};
    }
    return opened;
  }

  function errorText(file, error) {
    return file.name + (error.name === 'PasswordException'
      ? ' has a password, remove it first' : ' can not be read, maybe it is damaged');
  }

  function countText(number, word) {
    return number + ' ' + word + (number === 1 ? '' : 's');
  }

  async function draw(page, canvas) {
    const dense = window.devicePixelRatio || 1;
    const viewport = page.getViewport(WIDTH / page.getViewport(1).width * dense);
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    await page.render({canvasContext: canvas.getContext('2d'), viewport: viewport}).promise;
    page.cleanup();
  }

  async function drawNumber(canvas) {
    await draw(await pdf.getPage(Number(canvas.closest('li').getAttribute('data-page'))), canvas);
  }

  function drawVisible(entries) {
    entries.filter(entry => entry.isIntersecting).forEach(entry => {
      observer.unobserve(entry.target);
      drawNumber(entry.target).catch(() => {});
    });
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
    const opened = await open(file);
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
    if (!window.pdfjsLib) {
      return;
    }
    try {
      const opened = await open(file);
      if (mine === current) {
        const canvas = newCanvas(1.414);
        note.textContent = countText(opened.numPages, 'page');
        await draw(await opened.getPage(1), canvas);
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
    observer.disconnect();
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
    if (counts && !input.multiple) {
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
})();
