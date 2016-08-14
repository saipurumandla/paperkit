import argparse

from PyPDF2 import PdfFileReader, PdfFileWriter


def rotate(name, output, angle, pages=None):
    reader = PdfFileReader(name)
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if pages is None or number in pages:
            page.rotateClockwise(angle)
        writer.addPage(page)
    with open(output, 'wb') as f:
        writer.write(f)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Rotate pages of a pdf')
    parser.add_argument('input')
    parser.add_argument('angle', type=int, choices=[90, 180, 270], help='clockwise')
    parser.add_argument('-o', '--output', default='rotated.pdf')
    parser.add_argument('-p', '--pages', help='only these pages, like 1,3')
    args = parser.parse_args()
    pages = None
    if args.pages:
        pages = [int(p) for p in args.pages.split(',')]
    rotate(args.input, args.output, args.angle, pages)
    print('saved to {}'.format(args.output))
