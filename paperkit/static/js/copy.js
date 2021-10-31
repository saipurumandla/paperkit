import {
  PDFDocument, PDFObjectCopier, PDFPage, ParseSpeeds
} from '../pdf-lib/pdf-lib.esm.min.js';
import {errorText} from './names.js';
import {Problem} from './local.js';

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
export function addPages(target, source) {
  const copier = PDFObjectCopier.for(source.context, target.context);
  source.getPages().forEach(page => {
    const ref = copier.copy(page.ref);
    target.addPage(PDFPage.of(target.context.lookup(ref), ref, target));
  });
}

export async function savePdf(pdf, name) {
  return new File([await pdf.save()], name, {type: 'application/pdf'});
}
