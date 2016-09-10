import argparse
import sys

from PyPDF2 import PdfFileReader, PdfFileWriter

from pages import parse_pages


def remove(name, output, pages):
    reader = PdfFileReader(name)
    unwanted = parse_pages(pages, reader.getNumPages())
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if number not in unwanted:
            writer.addPage(page)
    if writer.getNumPages() == 0:
        raise ValueError('cant remove every page')
    with open(output, 'wb') as f:
        writer.write(f)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Remove pages from a pdf')
    parser.add_argument('input')
    parser.add_argument('pages', help='pages to remove, like 1,4-6')
    parser.add_argument('-o', '--output', default='removed.pdf')
    args = parser.parse_args()
    try:
        remove(args.input, args.output, args.pages)
    except ValueError as e:
        sys.exit(str(e))
    print('saved to {}'.format(args.output))
