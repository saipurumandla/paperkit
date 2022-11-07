import os

from paperkit import tools
from paperkit.files import make_zip, zip_with_names


def number(options, name):
    try:
        return int(options[name])
    except ValueError:
        raise ValueError(f'{name.replace("_", " ")} must be a number')


def length(options, name):
    try:
        return float((options[name] or '0').replace(',', '.'))
    except ValueError:
        raise ValueError(f'{name} must be a number')


def merge(files, folder, options):
    output = os.path.join(folder, 'merged.pdf')
    tools.merge(list(files), output)
    return output


def split(files, folder, options):
    path, name = list(files.items())[0]
    parts = tools.split(path, os.path.join(folder, 'pages'), number(options, 'pages'))
    output = os.path.join(folder, 'split.zip')
    make_zip(parts, output, name)
    return output


def rotate(files, folder, options):
    output = os.path.join(folder, 'rotated.pdf')
    tools.rotate(list(files)[0], output, number(options, 'angle'), options['pages'])
    return output


def remove(files, folder, options):
    output = os.path.join(folder, 'removed.pdf')
    tools.remove(list(files)[0], output, options['pages'])
    return output


def reorder(files, folder, options):
    output = os.path.join(folder, 'reordered.pdf')
    tools.reorder(list(files)[0], output, options['order'])
    return output


def crop(files, folder, options):
    output = os.path.join(folder, 'cropped.pdf')
    margins = [length(options, side) for side in ('top', 'right', 'bottom', 'left')]
    tools.crop(list(files)[0], output, margins, options['pages'])
    return output


def images_to_pdf(files, folder, options):
    output = os.path.join(folder, 'images.pdf')
    tools.images_to_pdf(list(files), output, options['paper'])
    return output


def watermark(files, folder, options):
    output = os.path.join(folder, 'watermark.pdf')
    tools.watermark(list(files)[0], output, options['text'], options['place'],
                    number(options, 'opacity'))
    return output


def page_numbers(files, folder, options):
    output = os.path.join(folder, 'numbered.pdf')
    tools.add_page_numbers(list(files)[0], output, options['place'], options['style'],
                           number(options, 'first'), number(options, 'from_page'))
    return output


def bates(files, folder, options):
    numbered = tools.add_bates_numbers(
        list(files), os.path.join(folder, 'numbered'), options['prefix'],
        number(options, 'first'), number(options, 'digits'), options['place'])
    output = os.path.join(folder, 'bates.zip')
    zip_with_names(numbered, output, files.values())
    return output


def password(files, folder, options):
    output = os.path.join(folder, 'locked.pdf')
    tools.add_password(list(files)[0], output, options['password'])
    return output


def unlock(files, folder, options):
    output = os.path.join(folder, 'unlocked.pdf')
    tools.unlock(list(files)[0], output, options['password'])
    return output


def hidden_data(files, folder, options):
    output = os.path.join(folder, 'clean.pdf')
    tools.remove_hidden_data(list(files)[0], output)
    return output


def redact(files, folder, options):
    output = os.path.join(folder, 'redacted.pdf')
    path = list(files)[0]
    boxes = options['boxes'].split(';')
    for kind in options['find'].split(','):
        if kind.strip():
            found = tools.find_text(path, kind.strip(), options['text'])
            boxes += [','.join(str(value) for value in place) for place in found]
    tools.redact(path, output, ';'.join(boxes))
    return output


def fill(files, folder, options):
    output = os.path.join(folder, 'filled.pdf')
    tools.fill_form(list(files)[0], output, options['values'])
    return output


def sign(files, folder, options):
    output = os.path.join(folder, 'signed.pdf')
    tools.sign(list(files)[0], output, options['key'], options['password'], options['reason'])
    return output


QUICK_TOOLS = {
    'merge': merge,
    'split': split,
    'rotate': rotate,
    'remove': remove,
    'reorder': reorder,
    'crop': crop,
    'images_to_pdf': images_to_pdf,
    'watermark': watermark,
    'page_numbers': page_numbers,
    'bates': bates,
    'password': password,
    'unlock': unlock,
    'hidden_data': hidden_data,
    'redact': redact,
    'fill': fill,
    'sign': sign,
}
