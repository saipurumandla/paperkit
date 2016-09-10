import argparse
import sys

from PyPDF2 import PdfFileReader, PdfFileWriter

from pages import parse_pages


def rotate(name, output, angle, pages=None):
    reader = PdfFileReader(name)
    if pages:
        wanted = parse_pages(pages, reader.getNumPages())
    else:
        wanted = range(1, reader.getNumPages() + 1)
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if number in wanted:
            page.rotateClockwise(angle)
        writer.addPage(page)
    with open(output, 'wb') as f:
        writer.write(f)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Rotate pages of a pdf')
    parser.add_argument('input')
    parser.add_argument('angle', type=int, choices=[90, 180, 270], help='clockwise')
    parser.add_argument('-o', '--output', default='rotated.pdf')
    parser.add_argument('-p', '--pages', help='only these pages, like 1,4-6')
    args = parser.parse_args()
    try:
        rotate(args.input, args.output, args.angle, args.pages)
    except ValueError as e:
        sys.exit(str(e))
    print('saved to {}'.format(args.output))
