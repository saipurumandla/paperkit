from paperkit.tools.stamp import PLACES, draw_at, stamp

SIZE = 11
STYLES = {
    'number': '{number}',
    'total': '{number} / {last}',
    'page': 'Page {number}',
    'page total': 'Page {number} of {last}',
}


def add_page_numbers(name, output, place='bottom', style='number', first=1, from_page=1):
    """First is the number printed on page from_page, pages before it stay empty."""
    if place not in PLACES:
        raise ValueError('this place does not exist')
    if style not in STYLES:
        raise ValueError('this style does not exist')
    if not 0 <= first <= 1000000:
        raise ValueError('the first number must be between 0 and 1000000')

    def draw(page, total, width, height):
        if not 1 <= from_page <= total:
            raise ValueError(f'no page {from_page}, the file has {total}')
        if page < from_page:
            return ''
        text = STYLES[style].format(number=first + page - from_page,
                                    last=first + total - from_page)
        return '0 g ' + draw_at(text, place, SIZE, width, height)
    stamp(name, output, draw)
