import pickle

import pytest

from paperkit import options
from paperkit.catalog import TOOLS
from paperkit.options import defaults, read_options


@pytest.mark.parametrize(
    'model,values,expected',
    [
        (options.Rotate, {'angle': '180'}, {'angle': 180, 'pages': ''}),
        (
            options.Crop,
            {'top': '1,5', 'left': ' 2 ', 'right': ''},
            {'top': 1.5, 'right': 0, 'bottom': 0, 'left': 2, 'pages': ''},
        ),
        (options.PdfToJpg, {'dpi': 75, 'pages': '2'}, {'dpi': 75, 'pages': '2'}),
    ],
)
def test_text_from_a_form(model, values, expected):
    assert read_options(model, values).model_dump() == expected


@pytest.mark.parametrize(
    'model,values,message',
    [
        (options.Rotate, {'angle': '45'}, 'angle must be 90, 180 or 270'),
        (options.Rotate, {'angle': 'x'}, 'angle must be 90, 180 or 270'),
        (options.Compress, {'level': 'most'}, "level must be 'light', 'normal' or 'strong'"),
        (options.PageNumbers, {'from_page': 'two'}, 'from page must be a number'),
        (options.PageNumbers, {'from_page': '0'}, 'from page must be 1 or more'),
        (options.Split, {'pages': 1.5}, 'pages must be a whole number'),
        (options.Crop, {'top': 'x'}, 'top must be a number'),
        (options.Watermark, {'text': 'a', 'opacity': '101'}, 'opacity must be 100 or less'),
        (options.Watermark, {}, 'text is missing'),
        (options.Watermark, {'text': ['a']}, 'text is wrong'),
        (options.Options, {'level': 'normal'}, 'level is not an option of this tool'),
    ],
)
def test_wrong_options(model, values, message):
    with pytest.raises(ValueError) as e:
        read_options(model, values)
    assert str(e.value) == message


@pytest.mark.parametrize('tool', TOOLS.values(), ids=list(TOOLS))
def test_every_tool_has_options(tool):
    schema = tool.options.model_json_schema()
    assert schema['additionalProperties'] is False
    assert set(defaults(tool.options)) == set(schema['properties'])


def test_secrets_are_not_shown():
    sign = read_options(options.Sign, {'password': 'blue7', 'key': b'private'})
    assert 'blue7' not in repr(sign) and 'private' not in repr(sign)
    assert 'key' not in options.Sign.model_json_schema()['properties']
    assert pickle.loads(pickle.dumps(sign)) == sign
