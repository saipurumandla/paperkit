export const WIDTH = 160;
export const available = Boolean(window.pdfjsLib);

if (available) {
  pdfjsLib.GlobalWorkerOptions.workerSrc = document.getElementById('thumbs').dataset.worker;
}

function readFile(file) {
  return new Promise(function (resolve, reject) {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsArrayBuffer(file);
  });
}

export async function openPdf(file, refuseLocked) {
  // no eval, the file can come from a stranger
  const opened = await pdfjsLib.getDocument({
    data: await readFile(file),
    isEvalSupported: false
  }).promise;
  if (refuseLocked && await opened.getPermissions()) {
    opened.destroy();
    throw {name: 'PasswordException'};
  }
  return opened;
}

export async function drawPage(page, canvas) {
  const dense = window.devicePixelRatio || 1;
  const viewport = page.getViewport(WIDTH / page.getViewport(1).width * dense);
  canvas.width = viewport.width;
  canvas.height = viewport.height;
  await page.render({canvasContext: canvas.getContext('2d'), viewport: viewport}).promise;
  page.cleanup();
}
