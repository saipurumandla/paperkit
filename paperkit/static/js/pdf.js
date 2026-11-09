export const WIDTH = 160;
export const available = Boolean(window.pdfjsLib);

if (available) {
  pdfjsLib.GlobalWorkerOptions.workerSrc = document.getElementById('thumbs').dataset.worker;
}

const CHUNK = 1024 * 1024;
// smaller ones are faster in one piece
const BIG = 100 * CHUNK;

function readFile(file) {
  return new Promise(function (resolve, reject) {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsArrayBuffer(file);
  });
}

// gives the worker only the parts of the file it asks for
function readParts(file) {
  const parts = new pdfjsLib.PDFDataRangeTransport(file.size, null);
  parts.requestDataRange = async (begin, end) => {
    try {
      parts.onDataRange(begin, new Uint8Array(await readFile(file.slice(begin, end))));
    } catch (error) {
      // the file was moved or changed after it was chosen
      parts.abort();
    }
  };
  return parts;
}

export async function openPdf(file, refuseLocked) {
  // no eval, the file can come from a stranger
  const opened = await pdfjsLib.getDocument({
    ...file.size > BIG
      ? {range: readParts(file), rangeChunkSize: CHUNK, disableAutoFetch: true, disableStream: true}
      : {data: await readFile(file)},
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
