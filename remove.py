import argparse
import sys

from PyPDF2 import PdfFileReader, PdfFileWriter


def remove(name, output, pages):
    reader = PdfFileReader(name)
    total = reader.getNumPages()
    writer = PdfFileWriter()
    for number in pages:
        if number < 1 or number > total:
            raise ValueError('no page {}, the file has {}'.format(number, total))
    for number, page in enumerate(reader.pages, 1):
        if number not in pages:
            writer.addPage(page)
    if writer.getNumPages() == 0:
        raise ValueError('cant remove every page')
    with open(output, 'wb') as f:
        writer.write(f)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Remove pages from a pdf')
    parser.add_argument('input')
    parser.add_argument('pages', help='pages to remove, like 2,5')
    parser.add_argument('-o', '--output', default='removed.pdf')
    args = parser.parse_args()
    try:
        remove(args.input, args.output, [int(p) for p in args.pages.split(',')])
    except ValueError as e:
        sys.exit(str(e))
    print('saved to {}'.format(args.output))
