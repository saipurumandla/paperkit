import argparse

from PyPDF2 import PdfFileReader, PdfFileWriter


def rotate(name, output, angle):
    reader = PdfFileReader(name)
    writer = PdfFileWriter()
    for page in reader.pages:
        writer.addPage(page.rotateClockwise(angle))
    with open(output, 'wb') as f:
        writer.write(f)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Rotate pages of a pdf')
    parser.add_argument('input')
    parser.add_argument('angle', type=int, choices=[90, 180, 270], help='clockwise')
    parser.add_argument('-o', '--output', default='rotated.pdf')
    args = parser.parse_args()
    rotate(args.input, args.output, args.angle)
    print('saved to {}'.format(args.output))
