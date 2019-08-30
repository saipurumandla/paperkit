from paperkit.tools.stamp import PLACES, check_text, draw_across, draw_at, stamp

SIZE = 28


def watermark(name, output, text, place='across', opacity=30):
    """Opacity is in percent."""
    text = check_text(text)
    if place != 'across' and place not in PLACES:
        raise ValueError('this place does not exist')
    if not 5 <= opacity <= 100:
        raise ValueError('opacity must be between 5 and 100')

    def draw(number, total, width, height):
        if place == 'across':
            return '0.2 g ' + draw_across(text, width, height)
        return '0.2 g ' + draw_at(text, place, SIZE, width, height)
    stamp(name, output, draw, opacity / 100)
