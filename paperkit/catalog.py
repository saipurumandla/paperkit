from collections import namedtuple


# here means the browser does the work and the file is not sent
# extra are names of other files a tool needs
class Tool(namedtuple('Tool', 'name title text icon options kind least many here extra',
                      defaults=({}, 'pdf', 1, False, False, ()))):
    @property
    def url(self):
        return '/' + self.name.replace('_', '-')


GROUPS = [
    ('Pages', [
        Tool('merge', 'Merge', 'many files into one', 'layers',
             least=2, many=True, here=True),
        Tool('split', 'Split', 'one file into smaller ones', 'scissors',
             {'pages': '1'}, here=True),
        Tool('rotate', 'Rotate', 'pages that lie on the side', 'rotate-cw',
             {'angle': '90', 'pages': ''}, here=True),
        Tool('remove', 'Remove pages', 'leave out what you dont need', 'trash-2',
             {'pages': ''}),
        Tool('reorder', 'Move pages', 'put them in another order', 'move',
             {'order': ''}),
        Tool('crop', 'Crop margins', 'cut white or dark borders', 'crop',
             {'top': '0', 'right': '0', 'bottom': '0', 'left': '0', 'pages': ''}),
    ]),
    ('Scans', [
        Tool('ocr', 'Ocr', 'search and copy text in a scan', 'search',
             {'language': 'eng'}),
        Tool('straighten', 'Straighten scans', 'that went in crooked', 'align-left'),
        Tool('blank', 'Drop blank pages', 'the empty back sides', 'file'),
        Tool('compress', 'Compress', 'small enough for email', 'minimize-2',
             {'level': 'normal'}),
    ]),
    ('Make a pdf', [
        Tool('images_to_pdf', 'Images to pdf', 'for photos of paper', 'image',
             {'paper': ''}, kind='image', many=True),
        Tool('office', 'Office to pdf', 'letters, tables and slides', 'file-text',
             kind='office'),
        Tool('web_page', 'Web page to pdf', 'keep an article or a receipt', 'globe',
             {'url': ''}, kind=None, least=0),
    ]),
    ('Take pictures out', [
        Tool('pdf_to_jpg', 'Pdf to jpg', 'a picture of every page', 'camera',
             {'dpi': '150', 'pages': ''}),
        Tool('extract_images', 'Extract images', 'the photos inside of a pdf', 'download'),
    ]),
    ('Write on pages', [
        Tool('fill', 'Fill a form', 'type into the fields', 'edit',
             {'values': ''}),
        Tool('watermark', 'Watermark', 'draft or copy on every page', 'droplet',
             {'text': '', 'place': 'across', 'opacity': '30'}),
        Tool('page_numbers', 'Page numbers', 'on the top or bottom', 'hash',
             {'place': 'bottom', 'style': 'number', 'first': '1', 'from_page': '1'}),
        Tool('bates', 'Bates numbers', 'one number over many files', 'list',
             {'prefix': '', 'first': '1', 'digits': '6', 'place': 'bottom right'},
             many=True),
    ]),
    ('Private papers', [
        Tool('password', 'Add a password', 'before you send it', 'lock',
             {'password': ''}),
        Tool('sign', 'Sign', 'by hand or with a key file', 'award',
             {'place': '', 'password': '', 'reason': ''}, extra=('key', 'picture')),
        Tool('unlock', 'Remove a password', 'from a file you can open', 'unlock',
             {'password': ''}),
        Tool('hidden_data', 'Remove hidden data', 'author, dates and more', 'eye-off'),
        Tool('redact', 'Redact', 'black out names and numbers', 'edit-3',
             {'boxes': '', 'find': '', 'text': ''}),
        Tool('repair', 'Repair', 'a file that does not open', 'tool'),
    ]),
]
TOOLS = {tool.name: tool for group, tools in GROUPS for tool in tools}
