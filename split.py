import argparse
import os

from PyPDF2 import PdfFileReader, PdfFileWriter


def split(name, outdir, every=1):
    reader = PdfFileReader(name)
    base = os.path.splitext(os.path.basename(name))[0]
    files = []
    total = reader.getNumPages()
    for start in range(0, total, every):
        writer = PdfFileWriter()
        for i in range(start, min(start + every, total)):
            writer.addPage(reader.getPage(i))
        path = os.path.join(outdir, '{}-{}.pdf'.format(base, len(files) + 1))
        with open(path, 'wb') as f:
            writer.write(f)
        files.append(path)
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Split a pdf into smaller files')
    parser.add_argument('input')
    parser.add_argument('-d', '--dir', default='.', help='folder for the new files')
    parser.add_argument('-n', '--every', type=int, default=1, metavar='N',
                        help='pages in each file, default 1')
    args = parser.parse_args()
    if args.every < 1:
        parser.error('--every must be 1 or more')
    os.makedirs(args.dir, exist_ok=True)
    for path in split(args.input, args.dir, args.every):
        print(path)
