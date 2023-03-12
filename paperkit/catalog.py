from collections import namedtuple


# here means the browser does the work and the file is not sent
# extra are names of other files a tool needs
# words are for the search, when people call it something else
class Tool(namedtuple('Tool', 'name title text icon options kind least many here extra words',
                      defaults=({}, 'pdf', 1, False, False, (), ''))):
    @property
    def url(self):
        return '/' + self.name.replace('_', '-')


GROUPS = [
    ('Pages', [
        Tool('merge', 'Merge', 'many files into one', 'layers',
             least=2, many=True, here=True,
             words='combine join put together append'),
        Tool('split', 'Split', 'one file into smaller ones', 'scissors',
             {'pages': '1'}, here=True,
             words='divide separate cut'),
        Tool('rotate', 'Rotate', 'pages that lie on the side', 'rotate-cw',
             {'angle': '90', 'pages': ''}, here=True,
             words='turn flip sideways upside down'),
        Tool('remove', 'Remove pages', 'leave out what you dont need', 'trash-2',
             {'pages': ''},
             words='delete cut take out'),
        Tool('reorder', 'Move pages', 'put them in another order', 'move',
             {'order': ''},
             words='sort arrange order drag'),
        Tool('crop', 'Crop margins', 'cut white or dark borders', 'crop',
             {'top': '0', 'right': '0', 'bottom': '0', 'left': '0', 'pages': ''},
             words='trim cut edge border'),
    ]),
    ('Scans', [
        Tool('ocr', 'Ocr', 'search and copy text in a scan', 'search',
             {'language': 'eng'},
             words='scan recognize text searchable read'),
        Tool('straighten', 'Straighten scans', 'that went in crooked', 'align-left',
             words='deskew crooked tilt rotate scan'),
        Tool('blank', 'Drop blank pages', 'the empty back sides', 'file',
             words='empty white remove delete'),
        Tool('compress', 'Compress', 'small enough for email', 'minimize-2',
             {'level': 'normal'},
             words='shrink reduce smaller size email optimize'),
    ]),
    ('Make a pdf', [
        Tool('images_to_pdf', 'Images to pdf', 'for photos of paper', 'image',
             {'paper': ''}, kind='image', many=True,
             words='photo jpg jpeg png picture convert'),
        Tool('office', 'Office to pdf', 'letters, tables and slides', 'file-text',
             kind='office',
             words='word excel powerpoint doc docx xls xlsx ppt pptx odt ods odp convert'),
        Tool('web_page', 'Web page to pdf', 'keep an article or a receipt', 'globe',
             {'url': ''}, kind=None, least=0,
             words='html url website address save link'),
    ]),
    ('Take pictures out', [
        Tool('pdf_to_jpg', 'Pdf to jpg', 'a picture of every page', 'camera',
             {'dpi': '150', 'pages': ''},
             words='image png photo convert export'),
        Tool('extract_images', 'Extract images', 'the photos inside of a pdf', 'download',
             words='photos get save export'),
    ]),
    ('Write on pages', [
        Tool('fill', 'Fill a form', 'type into the fields', 'edit',
             {'values': ''},
             words='form field type write'),
        Tool('watermark', 'Watermark', 'draft or copy on every page', 'droplet',
             {'text': '', 'place': 'across', 'opacity': '30'},
             words='stamp draft copy text'),
        Tool('page_numbers', 'Page numbers', 'on the top or bottom', 'hash',
             {'place': 'bottom', 'style': 'number', 'first': '1', 'from_page': '1'},
             words='numbering count'),
        Tool('bates', 'Bates numbers', 'one number over many files', 'list',
             {'prefix': '', 'first': '1', 'digits': '6', 'place': 'bottom right'},
             many=True,
             words='stamp court legal numbering'),
    ]),
    ('Private papers', [
        Tool('password', 'Add a password', 'before you send it', 'lock',
             {'password': ''},
             words='lock protect encrypt secure'),
        Tool('sign', 'Sign', 'by hand or with a key file', 'award',
             {'place': '', 'password': '', 'reason': ''}, extra=('key', 'picture'),
             words='signature certificate p12 contract'),
        Tool('unlock', 'Remove a password', 'from a file you can open', 'unlock',
             {'password': ''},
             words='decrypt open printing protect'),
        Tool('hidden_data', 'Remove hidden data', 'author, dates and more', 'eye-off',
             words='metadata exif clean author privacy'),
        Tool('redact', 'Redact', 'black out names and numbers', 'edit-3',
             {'boxes': '', 'find': '', 'text': ''},
             words='black out hide censor private iban email phone'),
        Tool('repair', 'Repair', 'a file that does not open', 'tool',
             words='broken damaged fix corrupt recover'),
    ]),
]
TOOLS = {tool.name: tool for group, tools in GROUPS for tool in tools}
