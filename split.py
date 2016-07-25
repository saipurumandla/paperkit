import argparse
import os

from PyPDF2 import PdfFileReader, PdfFileWriter


def split(name, outdir):
    reader = PdfFileReader(name)
    base = os.path.splitext(os.path.basename(name))[0]
    files = []
    for i in range(reader.getNumPages()):
        writer = PdfFileWriter()
        writer.addPage(reader.getPage(i))
        path = os.path.join(outdir, '{}-{}.pdf'.format(base, i + 1))
        with open(path, 'wb') as f:
            writer.write(f)
        files.append(path)
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Save every page as its own pdf')
    parser.add_argument('input')
    parser.add_argument('-d', '--dir', default='.', help='folder for the new files')
    args = parser.parse_args()
    os.makedirs(args.dir, exist_ok=True)
    for path in split(args.input, args.dir):
        print(path)
