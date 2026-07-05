from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, SecretStr, ValidationError
from pydantic.json_schema import SkipJsonSchema


class Options(BaseModel):
    """What the user can choose. Form, api and worker all read the same one."""

    model_config = ConfigDict(extra='forbid')


def read_choice(value: Any) -> Any:
    # a form sends "90", and Literal does not turn it into a number
    return int(value) if isinstance(value, str) and value.isdecimal() else value


def read_length(value: Any) -> Any:
    return (value.strip() or '0').replace(',', '.') if isinstance(value, str) else value


Pages = Annotated[
    str, Field(title='Only these pages', description='like 1,4-6, empty is all pages')
]
Mm = Annotated[float, BeforeValidator(read_length), Field(ge=0, description='in mm')]
Place = Literal['top left', 'top', 'top right', 'center', 'bottom left', 'bottom', 'bottom right']


class Split(Options):
    pages: int = Field(1, ge=1, title='Pages in each new file')


class Rotate(Options):
    angle: Annotated[Literal[90, 180, 270], BeforeValidator(read_choice)] = Field(
        90, title='Turn', description='degrees, clockwise'
    )
    pages: Pages = ''


class Remove(Options):
    pages: str = Field(title='Pages to remove', description='like 1,4-6')


class Reorder(Options):
    order: str = Field(title='New order', description='every page once, like 3,1,2,4-9')


class Crop(Options):
    top: Mm = 0
    right: Mm = 0
    bottom: Mm = 0
    left: Mm = 0
    pages: Pages = ''


class ImagesToPdf(Options):
    paper: Literal['a4', 'letter', ''] = Field('', description='empty is same size as the image')


class WebPage(Options):
    url: str = Field(title='Address of the page')


class PdfToJpg(Options):
    dpi: Annotated[Literal[75, 150, 300], BeforeValidator(read_choice)] = 150
    pages: Pages = ''


class PdfToWord(Options):
    pages: Pages = ''


class Markdown(Options):
    pages: Pages = ''


class Compare(Options):
    look_at: Literal['text', 'pages'] = 'text'


class Tables(Options):
    pages: Pages = ''
    borders: Literal['lines', 'gaps'] = 'lines'


class Summary(Options):
    length: Literal['short', 'long'] = 'short'
    pages: Pages = ''


class Ask(Options):
    question: str = Field(min_length=3, max_length=500)
    pages: Pages = ''


class Translate(Options):
    # the ones a model of this size can write
    language: Literal[
        'english',
        'german',
        'french',
        'spanish',
        'italian',
        'portuguese',
        'dutch',
        'polish',
        'turkish',
        'russian',
        'ukrainian',
        'arabic',
        'chinese',
        'japanese',
    ] = 'english'
    pages: Pages = ''


class Compress(Options):
    level: Literal['light', 'normal', 'strong'] = Field('normal', title='How much')


class Ocr(Options):
    language: str = Field(
        'eng', title='Language of the text', description='code of tesseract, like eng or deu'
    )
    reader: Literal['tesseract', 'model'] = Field(
        'tesseract', title='Who reads it', description='model is a local vision model'
    )


class Flatten(Options):
    what: Literal['all', 'form', 'notes'] = Field('all', title='Make part of the page')


LANGUAGES = {
    'en': 'English',
    'de': 'German',
    'fr': 'French',
    'es': 'Spanish',
    'it': 'Italian',
    'nl': 'Dutch',
    'pt': 'Portuguese',
    'pl': 'Polish',
    'cs': 'Czech',
    'ro': 'Romanian',
    'sv': 'Swedish',
    'da': 'Danish',
    'tr': 'Turkish',
    'uk': 'Ukrainian',
    'ru': 'Russian',
    'el': 'Greek',
    'ar': 'Arabic',
    'zh': 'Chinese',
    'ja': 'Japanese',
    'hi': 'Hindi',
}


class Title(Options):
    title: str = Field('', max_length=200, title='Title')
    language: str = Field(
        '',
        pattern=r'^([a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8}){0,3})?$',
        title='Language of the text',
        description='code like en or de-CH, empty keeps it',
    )


class Fill(Options):
    values: str = Field(title='Values', description='json, like {"name": "Anna", "agree": true}')


class Watermark(Options):
    text: str = Field(description='up to 80 letters')
    place: Literal['across', Place] = 'across'
    opacity: int = Field(30, ge=5, le=100, description='in percent')


class PageNumbers(Options):
    place: Place = 'bottom'
    style: Literal['number', 'total', 'page', 'page total'] = Field('number', title='Looks like')
    first: int = Field(1, ge=0, le=1000000, title='First number')
    from_page: int = Field(1, ge=1, title='Begin on page')


class Bates(Options):
    prefix: str = Field('', title='Text before the number')
    first: int = Field(1, ge=0, title='First number')
    digits: int = Field(6, ge=1, le=12)
    place: Place = 'bottom right'


class Password(Options):
    password: SecretStr


class Unlock(Options):
    password: SecretStr = Field(SecretStr(''), title='Password of the file')


class Redact(Options):
    boxes: str = Field('', description='page,left,top,width,height in mm, with ; between boxes')
    find: str = Field(
        '', title='Look for', description='email, phone, iban, card or text, with , between'
    )
    text: str = Field('', title='This text', description='what to look for with find=text')


class Sign(Options):
    place: str = Field('', description='page,left,top,width,height in mm')
    password: SecretStr = Field(SecretStr(''), title='Password of the key file')
    reason: str = ''
    key: SkipJsonSchema[bytes] = Field(b'', repr=False)
    picture: SkipJsonSchema[bytes] = Field(b'', repr=False)


MESSAGES = {
    'missing': '{name} is missing',
    'extra_forbidden': '{name} is not an option of this tool',
    'literal_error': '{name} must be {expected}',
    'greater_than_equal': '{name} must be {ge} or more',
    'less_than_equal': '{name} must be {le} or less',
    'int_parsing': '{name} must be a number',
    'int_from_float': '{name} must be a whole number',
    'float_parsing': '{name} must be a number',
}


def read_options[Model: Options](model: type[Model], values: dict[str, Any]) -> Model:
    try:
        return model.model_validate(values)
    except ValidationError as e:
        # the rest of pydantic's text is for programmers
        first = e.errors()[0]
        name = str(first['loc'][0]).replace('_', ' ')
        text = MESSAGES.get(first['type'], '{name} is wrong')
        raise ValueError(text.format(name=name, **first.get('ctx', {}))) from None


def has_secret(model: type[Options]) -> bool:
    return any(field.annotation is SecretStr for field in model.model_fields.values())


def defaults(model: type[Options]) -> dict[str, str]:
    values = {}
    for name in model.model_json_schema()['properties']:
        field = model.model_fields[name]
        secret = isinstance(field.default, SecretStr)
        values[name] = '' if field.is_required() or secret else str(field.default)
    return values
