import {degrees} from '../pdf-lib/pdf-lib.esm.min.js';
import {loadPdf, savePdf} from './copy.js';
import {onlyFile, runHere} from './local.js';
import {readPages} from './pagelist.js';

runHere(async function (files) {
  const pdf = await loadPdf(onlyFile(files));
  const angle = Number(document.getElementById('angle').value);
  const text = document.getElementById('pages').value;
  const wanted = text ? readPages(text, pdf.getPageCount()) : null;
  pdf.getPages().forEach((page, i) => {
    if (!wanted || wanted.includes(i + 1)) {
      page.setRotation(degrees((page.getRotation().angle + angle + 360) % 360));
    }
  });
  return savePdf(pdf, 'rotated.pdf');
});
