import argparse

from PyPDF2 import PdfFileMerger


def merge(inputs, output):
    merger = PdfFileMerger()
    for name in inputs:
        merger.append(name)
    merger.write(output)
    merger.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Merge pdf files into one')
    parser.add_argument('inputs', nargs='+', help='pdf files, in order')
    parser.add_argument('-o', '--output', default='merged.pdf')
    args = parser.parse_args()
    merge(args.inputs, args.output)
    print('{} files saved to {}'.format(len(args.inputs), args.output))
