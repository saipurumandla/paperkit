import {PDFDocument} from '../pdf-lib/pdf-lib.esm.min.js';
import {addPages, loadPdf, savePdf} from './copy.js';
import {Problem, runHere} from './local.js';

runHere(async function (files) {
  if (files.length < 2) {
    throw new Problem('choose at least 2 files');
  }
  const merged = await PDFDocument.create();
  for (const file of files) {
    addPages(merged, await loadPdf(file));
  }
  return savePdf(merged, 'merged.pdf');
});
