import argparse
import sys

from paperkit import tools


def get_parser():
    parser = argparse.ArgumentParser(prog='paperkit', description='Small tools for pdf files')
    commands = parser.add_subparsers(dest='command', metavar='command')
    commands.required = True

    merge = commands.add_parser('merge', help='join pdf files into one')
    merge.add_argument('inputs', nargs='+', help='pdf files, in order')
    merge.add_argument('-o', '--output', default='merged.pdf')

    split = commands.add_parser('split', help='split a pdf into smaller files')
    split.add_argument('input')
    split.add_argument('-d', '--dir', default='.', help='folder for the new files')
    split.add_argument('-n', '--every', type=int, default=1, metavar='N',
                       help='pages in each file, default 1')

    rotate = commands.add_parser('rotate', help='rotate pages')
    rotate.add_argument('input')
    rotate.add_argument('angle', type=int, choices=[90, 180, 270], help='clockwise')
    rotate.add_argument('-p', '--pages', help='only these pages, like 1,4-6')
    rotate.add_argument('-o', '--output', default='rotated.pdf')

    remove = commands.add_parser('remove', help='remove pages')
    remove.add_argument('input')
    remove.add_argument('pages', help='pages to remove, like 1,4-6')
    remove.add_argument('-o', '--output', default='removed.pdf')
    return parser


def run(args):
    if args.command == 'split':
        for path in tools.split(args.input, args.dir, args.every):
            print(path)
        return
    if args.command == 'merge':
        tools.merge(args.inputs, args.output)
    elif args.command == 'rotate':
        tools.rotate(args.input, args.output, args.angle, args.pages)
    elif args.command == 'remove':
        tools.remove(args.input, args.output, args.pages)
    print('saved to {}'.format(args.output))


def main():
    args = get_parser().parse_args()
    try:
        run(args)
    except ValueError as e:
        sys.exit('paperkit: {}'.format(e))
    except FileNotFoundError as e:
        sys.exit('paperkit: no file {}'.format(e.filename))


if __name__ == '__main__':
    main()
