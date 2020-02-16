from collections import namedtuple

Tool = namedtuple('Tool', 'name title text icon')

GROUPS = [
    ('Pages', [
        Tool('merge', 'Merge', 'many files into one', 'layers'),
        Tool('split', 'Split', 'one file into smaller ones', 'scissors'),
        Tool('rotate', 'Rotate', 'pages that lie on the side', 'rotate-cw'),
        Tool('remove', 'Remove pages', 'leave out what you dont need', 'trash-2'),
        Tool('reorder', 'Move pages', 'put them in another order', 'move'),
        Tool('crop', 'Crop margins', 'cut white or dark borders', 'crop'),
    ]),
    ('Scans', [
        Tool('ocr', 'Ocr', 'search and copy text in a scan', 'search'),
        Tool('straighten', 'Straighten scans', 'that went in crooked', 'align-left'),
        Tool('blank', 'Drop blank pages', 'the empty back sides', 'file'),
        Tool('compress', 'Compress', 'small enough for email', 'minimize-2'),
    ]),
    ('Make a pdf', [
        Tool('images_to_pdf', 'Images to pdf', 'for photos of paper', 'image'),
        Tool('office', 'Office to pdf', 'letters, tables and slides', 'file-text'),
        Tool('web_page', 'Web page to pdf', 'keep an article or a receipt', 'globe'),
    ]),
    ('Take pictures out', [
        Tool('pdf_to_jpg', 'Pdf to jpg', 'a picture of every page', 'camera'),
        Tool('extract_images', 'Extract images', 'the photos inside of a pdf', 'download'),
    ]),
    ('Write on pages', [
        Tool('watermark', 'Watermark', 'draft or copy on every page', 'droplet'),
        Tool('page_numbers', 'Page numbers', 'on the top or bottom', 'hash'),
        Tool('bates', 'Bates numbers', 'one number over many files', 'list'),
    ]),
    ('Private papers', [
        Tool('password', 'Add a password', 'before you send it', 'lock'),
        Tool('unlock', 'Remove a password', 'from a file you can open', 'unlock'),
        Tool('hidden_data', 'Remove hidden data', 'author, dates and more', 'eye-off'),
        Tool('repair', 'Repair', 'a file that does not open', 'tool'),
    ]),
]
TOOLS = {tool.name: tool for group, tools in GROUPS for tool in tools}
