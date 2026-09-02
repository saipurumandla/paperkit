from collections import namedtuple

from paperkit import options

# here means the browser does the work and the file is not sent
# extra are names of other files a tool needs
# words are for the search, when people call it something else
# gives is what comes out, only a pdf can go into the next tool
# ordered means the files stay in the order of the form and there are exactly that many
# model means it needs ollama
# check means it answers something about the file and gives no new one
FIELDS = 'name title text icon options kind least many here extra words gives ordered model check'
DEFAULTS = (options.Options, 'pdf', 1, False, False, (), '', 'pdf', False, False, False)


class Tool(namedtuple('Tool', FIELDS, defaults=DEFAULTS)):
    @property
    def url(self):
        return '/' + self.name.replace('_', '-')

    @property
    def required(self):
        return [name for name, field in self.options.model_fields.items() if field.is_required()]

    @property
    def only_looks(self):
        """The next step of a workflow gets the same file and not the report."""
        return self.check and self.gives == 'txt'

    @property
    def in_workflows(self):
        # the options of a workflow wait in redis, no place for passwords and keys
        if self.extra or self.ordered:
            return False
        return not options.has_secret(self.options)


# fmt: off
GROUPS = [
    ('Pages', [
        Tool('merge', 'Merge', 'many files into one', 'layers',
             least=2, many=True, here=True,
             words='combine join put together append'),
        Tool('split', 'Split', 'one file into smaller ones', 'scissors',
             options.Split, here=True,
             words='divide separate cut', gives='zip'),
        Tool('rotate', 'Rotate', 'pages that lie on the side', 'rotate-cw',
             options.Rotate, here=True,
             words='turn flip sideways upside down'),
        Tool('remove', 'Remove pages', 'leave out what you dont need', 'trash-2',
             options.Remove,
             words='delete cut take out'),
        Tool('reorder', 'Move pages', 'put them in another order', 'move',
             options.Reorder,
             words='sort arrange order drag'),
        Tool('crop', 'Crop margins', 'cut white or dark borders', 'crop',
             options.Crop,
             words='trim cut edge border'),
    ]),
    ('Scans', [
        Tool('ocr', 'Ocr', 'search and copy text in a scan', 'search',
             options.Ocr,
             words='scan recognize text searchable read'),
        Tool('straighten', 'Straighten scans', 'that went in crooked', 'align-left',
             words='deskew crooked tilt rotate scan'),
        Tool('blank', 'Drop blank pages', 'the empty back sides', 'file',
             words='empty white remove delete'),
        Tool('compress', 'Compress', 'small enough for email', 'minimize-2',
             options.Compress,
             words='shrink reduce smaller size email optimize'),
    ]),
    ('Make a pdf', [
        Tool('images_to_pdf', 'Images to pdf', 'for photos of paper', 'image',
             options.ImagesToPdf, kind='image', many=True,
             words='photo jpg jpeg png picture convert'),
        Tool('office', 'Office to pdf', 'letters, tables and slides', 'file-text',
             kind='office',
             words='word excel powerpoint doc docx xls xlsx ppt pptx odt ods odp convert'),
        Tool('web_page', 'Web page to pdf', 'keep an article or a receipt', 'globe',
             options.WebPage, kind=None, least=0,
             words='html url website address save link'),
    ]),
    ('From a pdf', [
        Tool('pdf_to_word', 'Pdf to word', 'to change the text again', 'type',
             options.PdfToWord,
             words='docx convert edit export document', gives='docx'),
        Tool('markdown', 'Pdf to markdown', 'for notes, a wiki or a model', 'code',
             options.Markdown,
             words='md text convert export obsidian wiki', gives='md'),
        Tool('tables', 'Pdf to excel', 'only the tables', 'grid',
             options.Tables,
             words='xlsx table csv numbers export extract', gives='xlsx'),
        Tool('pdf_to_jpg', 'Pdf to jpg', 'a picture of every page', 'camera',
             options.PdfToJpg,
             words='image png photo convert export', gives='jpg or zip'),
        Tool('extract_images', 'Extract images', 'the photos inside of a pdf', 'download',
             words='photos get save export', gives='zip'),
        Tool('compare', 'Compare', 'what is new in a contract', 'columns',
             options.Compare, least=2, many=True, ordered=True,
             words='difference changes versions diff', gives='txt or pdf'),
    ]),
    ('Check and keep', [
        Tool('pdfa', 'Pdf/a for archive', 'looks the same in 20 years', 'archive',
             words='pdfa archive long time office court keep convert'),
        Tool('signatures', 'Check signatures', 'who signed, and was it changed', 'check-square',
             words='verify signed certificate key who valid', gives='txt', check=True),
        Tool('accessibility', 'Check accessibility', 'can a screen reader read it', 'eye',
             words='blind screen reader tags alt text ua wcag verify', gives='txt', check=True),
        Tool('title', 'Title and language', 'for screen readers and the window', 'tag',
             options.Title,
             words='accessibility name metadata lang screen reader'),
    ]),
    ('Read for me', [
        Tool('summary', 'Summary', 'the main points with page numbers', 'book-open',
             options.Summary, model=True,
             words='summarize short overview ai model tldr', gives='txt'),
        Tool('ask', 'Ask', 'an answer with its page', 'help-circle',
             options.Ask, model=True,
             words='question find answer search ai model', gives='txt'),
        Tool('translate', 'Translate', 'every page in your language', 'repeat',
             options.Translate, model=True,
             words='translation language english german ai model', gives='docx'),
        Tool('invoices', 'Invoices to a table', 'number, date and sum of many bills', 'credit-card',
             many=True,
             words='bill receipt excel xlsx csv tax accounting', gives='xlsx', check=True),
    ]),
    ('Write on pages', [
        Tool('fill', 'Fill a form', 'type into the fields', 'edit',
             options.Fill,
             words='form field type write'),
        Tool('flatten', 'Flatten', 'fix the form and notes on the page', 'minimize-2',
             options.Flatten,
             words='form field print lock comment annotation'),
        Tool('watermark', 'Watermark', 'draft or copy on every page', 'droplet',
             options.Watermark,
             words='stamp draft copy text'),
        Tool('page_numbers', 'Page numbers', 'on the top or bottom', 'hash',
             options.PageNumbers,
             words='numbering count'),
        Tool('bates', 'Bates numbers', 'one number over many files', 'list',
             options.Bates,
             many=True,
             words='stamp court legal numbering', gives='zip'),
    ]),
    ('Private papers', [
        Tool('password', 'Add a password', 'before you send it', 'lock',
             options.Password,
             words='lock protect encrypt secure'),
        Tool('sign', 'Sign', 'by hand or with a key file', 'award',
             options.Sign, extra=('key', 'picture'),
             words='signature certificate p12 contract'),
        Tool('unlock', 'Remove a password', 'from a file you can open', 'unlock',
             options.Unlock,
             words='decrypt open printing protect'),
        Tool('hidden_data', 'Remove hidden data', 'author, dates and more', 'eye-off',
             words='metadata exif clean author privacy'),
        Tool('redact', 'Redact', 'black out names and numbers', 'edit-3',
             options.Redact,
             words='black out hide censor private iban email phone'),
        Tool('repair', 'Repair', 'a file that does not open', 'tool',
             words='broken damaged fix corrupt recover'),
    ]),
]
# fmt: on
WORKFLOW = Tool('workflow', 'Workflow', 'tools one after another', 'chevrons-right')
TOOLS = {tool.name: tool for group, tools in GROUPS for tool in tools}
