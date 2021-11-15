import {
  PDFDocument, PDFObjectCopier, PDFPage, ParseSpeeds
} from '../pdf-lib/pdf-lib.esm.min.js';
import {Problem, errorText} from './names.js';

export async function loadPdf(file) {
  let pdf = null;
  try {
    pdf = await PDFDocument.load(await new Response(file).arrayBuffer(), {
      ignoreEncryption: true,
      parseSpeed: ParseSpeeds.Fastest,
      throwOnInvalidObject: true,
      updateMetadata: false
    });
    pdf.getPages();
  } catch (error) {
    throw new Problem(errorText(file, error));
  }
  if (pdf.isEncrypted) {
    throw new Problem(errorText(file, {name: 'PasswordException'}));
  }
  return pdf;
}

// copyPages of pdf-lib breaks links between pages, this keeps them
export function addPages(target, source, wanted = source.getPages()) {
  const copier = PDFObjectCopier.for(source.context, target.context);
  // a link would take its page along, so the other pages are away while we copy
  const others = source.getPages().filter(page => !wanted.includes(page));
  others.forEach(page => source.context.delete(page.ref));
  wanted.forEach(page => {
    const ref = copier.copy(page.ref);
    target.addPage(PDFPage.of(target.context.lookup(ref), ref, target));
  });
  others.forEach(page => source.context.assign(page.ref, page.node));
}

export async function savePdf(pdf, name) {
  return new File([await pdf.save()], name, {type: 'application/pdf'});
}
