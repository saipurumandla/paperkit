import {PDFDocument} from '../pdf-lib/pdf-lib.esm.min.js';
import {zipSync} from '../fflate/fflate.js';
import {addPages, loadPdf} from './copy.js';
import {onlyFile, runHere} from './local.js';
import {Problem, safeName} from './names.js';

runHere(async function (files) {
  const file = onlyFile(files);
  const every = Number(document.getElementById('pages').value);
  if (!(every >= 1)) {
    throw new Problem('need at least 1 page in each file');
  }
  const pdf = await loadPdf(file);
  const pages = pdf.getPages();
  const name = safeName(file.name.replace(/\.[^.]*$/, '')) || 'file';
  const parts = {};
  for (let start = 0; start < pages.length; start += every) {
    const part = await PDFDocument.create();
    addPages(part, pdf, pages.slice(start, start + every));
    parts[`${name}-${start / every + 1}.pdf`] = await part.save();
  }
  return new File([zipSync(parts, {level: 0})], 'split.zip', {type: 'application/zip'});
});
